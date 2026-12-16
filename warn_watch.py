"""
warn_watch.py: weekly tracker of WARN layoff notices, matched to listed stock tickers.

What it does, in plain English:
  1. The WARN Act makes employers with 100+ workers give 60 days' notice before a plant
     closing or mass layoff. States post those notices on their websites, each in its own
     format. The free `warn-scraper` package (Big Local News, Stanford) knows how to download
     ~40 of them. This script runs it for every state, several at a time.
  2. It tidies each state's table into the same columns: state, company, notice date,
     effective date, workers, place, and whether it's a closure or a layoff.
  3. It matches each employer to a listed company (SEC's ticker list), using exact names,
     names that start with the listed company's name ("AMAZON COM SERVICES" -> Amazon.com),
     and the hand-made aliases in warn.yaml (Whole Foods -> AMZN).
  4. For each listed company it asks: is this NEW (first notice in a year?), is it BIG (share
     of all employees, from Yahoo Finance), is it a CLOSURE, and has the company told
     investors yet (an SEC 8-K item 2.05 "exit or disposal costs" in the last 6 months)?
  5. Writes data/warn/LATEST.md (with the "why it matters" box from why.yaml),
     data/warn/notices.csv (all notices, 2 years) and data/warn/public_matches.csv.

Free, no keys, runs on GitHub's computers. Guide: WARN.md.
"""
import concurrent.futures as cf
import datetime as dt
import os
import re
import shutil
import subprocess
import sys
import tempfile
import time

import pandas as pd
import requests
import yaml

from altdata import common

OUT = "data/warn"
TODAY = pd.Timestamp(common.today())


def load():
    with open("warn.yaml") as f:
        cfg = yaml.safe_load(f)
    cfg.setdefault("aliases", {})
    cfg.setdefault("not_public", {})
    return cfg


def watchlist_tickers():
    try:
        with open("watchlist.yaml") as f:
            w = yaml.safe_load(f) or {}
        return [str(c["ticker"]).upper() for c in w.get("companies", []) if c.get("ticker")]
    except Exception:
        return []


# ---------------------------------------------------------------- 1. download every state

def all_states():
    try:
        from warn import utils
        return sorted(s.lower() for s in utils.get_all_scrapers())
    except Exception as e:
        print("warn-scraper not installed?", e)
        return []


def scrape_state(st, data_dir, cache_dir, timeout):
    t0 = time.time()
    exe = shutil.which("warn-scraper") or "warn-scraper"
    try:
        p = subprocess.run([exe, st, "--data-dir", data_dir, "--cache-dir", cache_dir, "-l", "WARNING"],
                           capture_output=True, text=True, timeout=timeout)
        path = os.path.join(data_dir, f"{st}.csv")
        if p.returncode == 0 and os.path.exists(path):
            return st, path, f"ok in {time.time() - t0:.0f}s"
        err = (p.stderr or p.stdout or "").strip().splitlines()
        return st, None, (err[-1] if err else f"exit {p.returncode}")[:160]
    except subprocess.TimeoutExpired:
        return st, None, f"timed out after {timeout}s"
    except Exception as e:
        return st, None, str(e)[:160]


# Our own simple downloaders for big states whose warn-scraper module breaks: each posts an Excel file.
DIRECT = {
    "ca": ("https://edd.ca.gov/en/jobs_and_training/Layoff_Services_WARN", r"warn[^\"']*\.xlsx"),
    "tx": ("https://www.twc.texas.gov/data-reports/warn-notice", r"warn-act-listings-\d{4}[^\"']*\.xlsx"),
}


def direct_state(st, data_dir):
    """Find the Excel link(s) on the state's WARN page, download them, save one CSV."""
    from urllib.parse import urljoin
    page, rx = DIRECT[st]
    r = requests.get(page, headers={"User-Agent": common.user_agent()}, timeout=60)
    r.raise_for_status()
    links = sorted(set(re.findall(r"href=[\"']([^\"']*?" + rx + r")", r.text, re.I)))
    links = [l if isinstance(l, str) else l[0] for l in links][-3:]
    if not links:
        raise RuntimeError("no Excel link on the page")
    frames = []
    for href in links:
        x = requests.get(urljoin(page, href), headers={"User-Agent": common.user_agent()}, timeout=90)
        x.raise_for_status()
        path = os.path.join(data_dir, f"{st}_raw.xlsx")
        open(path, "wb").write(x.content)
        for sheet in pd.read_excel(path, sheet_name=None, header=None).values():
            # the header row is the first row that mentions a company
            hit = sheet.index[sheet.astype(str).apply(lambda row: row.str.contains("ompany|mployer", na=False).any(), axis=1)]
            if len(hit):
                h = hit[0]
                t = sheet.iloc[h + 1:].copy()
                t.columns = [str(c).strip() for c in sheet.iloc[h]]
                frames.append(t)
    if not frames:
        raise RuntimeError("Excel file had no company column")
    out = os.path.join(data_dir, f"{st}.csv")
    pd.concat(frames, ignore_index=True).to_csv(out, index=False)
    return out


# ---------------------------------------------------------------- 2. one format for all states

def pick(cols, *needles, avoid=()):
    """First column whose name has a word starting with each word of a needle (tried in order).
    E.g. needle "notice date" finds "Date of WARN Notice" and "notice_date"."""
    toks = {c: re.findall(r"[a-z0-9#]+", str(c).lower()) for c in cols}
    for n in needles:
        for c, t in toks.items():
            if all(any(x.startswith(w) for x in t) for w in n.split()) and \
                    not any(any(x.startswith(a) for x in t) for a in avoid):
                return c
    return None


def num(x):
    m = re.search(r"\d[\d,]*", str(x))
    return float(m.group().replace(",", "")) if m else float("nan")


def tidy(st, path):
    raw = pd.read_csv(path, dtype=str, on_bad_lines="skip", encoding_errors="replace")
    raw.columns = [str(c).strip() for c in raw.columns]
    cols = list(raw.columns)
    company = pick(cols, "company", "employer", "business legal", "organization", "location name",
                   "business name", "name", avoid=("contact", "county", "union", "parent", "file", "doing"))
    notice = pick(cols, "notice date", "warn date", "received", "notification date", "letter date",
                  "filed", "posted", "notice", avoid=("effective", "end", "layoff", "type", "id", "url"))
    effective = pick(cols, "effective", "layoff date", "layoff start", "layoff begin", "separation",
                     "closing date", "closure date", "begin", "start date", "impact date", "action date",
                     avoid=("notice", "received", "end"))
    if notice is None:
        notice = pick(cols, "date", avoid=("effective", "end", "layoff", "separation", "begin", "updat", "modified"))
    workers = pick(cols, "employees affected", "affected workers", "number affected", "workers",
                   "permanent job", "jobs", "laid off", "affected", "employees", "emp", "headcount", "total",
                   avoid=("phone", "zip", "naics", "fein", "temporar", "reduced", "furlough"))
    place = pick(cols, "city", "location city", "location", "site", "address", "county", "region", "area",
                 avoid=("name", "state", "zip", "number"))
    kind = pick(cols, "layoff closure", "closure", "closing", "type", "event", "action", avoid=("date", "start", "reason"))
    if company is None:
        return pd.DataFrame(), cols

    def dates(col):
        if not col:
            return pd.NaT
        x = pd.to_datetime(raw[col].astype(str).str.strip(), errors="coerce", format="mixed")
        return x.where((x.dt.year >= 2000) & (x.dt.year <= TODAY.year + 2))

    kinds = raw[kind].fillna("").astype(str).str.strip().str[:40] if kind else ""
    if kind and re.search(r"clos", str(kind), re.I):       # a "Closing? Yes/No" style column
        kinds = kinds.where(~kinds.str.match(r"(?i)^(y|yes)$"), "Closure").where(~kinds.str.match(r"(?i)^(n|no)$"), "Layoff")
    df = pd.DataFrame({
        "state": st.upper(),
        "company": raw[company].fillna("").astype(str).str.strip(),
        "notice_date": dates(notice),
        "effective_date": dates(effective),
        # a single WARN notice over 20,000 workers is a typo (or a whole-company count), so drop it
        "workers": raw[workers].map(num).where(lambda x: x <= 20000) if workers else float("nan"),
        "place": raw[place].fillna("").astype(str).str.strip().str[:60] if place else "",
        "kind": kinds,
    })
    # Some states only give an effective date: use it so the notice still has a date.
    # A notice can't be dated in the future (typos): cap at today.
    df["notice_date"] = df["notice_date"].fillna(df["effective_date"] - pd.Timedelta(days=60)).clip(upper=TODAY)
    df.attrs["picked"] = dict(company=company, notice=notice, effective=effective, workers=workers, place=place, kind=kind)
    df = df[df["company"].str.len() > 1]
    return df, cols


def is_closure(row):
    t = f"{row.get('kind', '')}".lower()
    return bool(re.search(r"clos|shut|^cl\b|^pc\b", t)) and "temporar" not in t


# ---------------------------------------------------------------- 3. match to listed tickers

SUFFIX = {"INC", "INCORPORATED", "CORP", "CORPORATION", "CO", "COMPANY", "LLC", "L L C", "LP", "LLP",
          "LTD", "LIMITED", "PLC", "HOLDINGS", "HOLDING", "GROUP", "THE", "NA", "SA", "AG", "NV",
          "SE", "USA", "US", "DE", "NEW", "CL", "A", "B", "TRUST", "OPERATING", "CORPORATE"}
# Single words that are too ordinary to match on their own (lots of unrelated employers start with them)
GENERIC = {"AMERICAN", "UNITED", "GENERAL", "NATIONAL", "FIRST", "INTERNATIONAL", "GLOBAL", "HEALTH",
           "CARE", "HEALTHCARE", "SERVICES", "SOLUTIONS", "SYSTEMS", "COMMUNITY", "CENTER", "HOME",
           "CAPITAL", "ENERGY", "STAFFING", "MANAGEMENT", "MEDICAL", "PACIFIC", "WESTERN", "SOUTHERN",
           "NORTHERN", "EASTERN", "CENTRAL", "ADVANCED", "APPLIED", "INTEGRATED", "PREMIER", "SUMMIT",
           "PIONEER", "LIBERTY", "STAR", "GOLDEN", "ATLANTIC", "MIDWEST", "CITY", "COUNTY", "STATE",
           "UNIVERSAL", "STANDARD", "SECURITY", "LOGISTICS", "TRANSPORT", "FOODS", "FOOD", "MARKET",
           "TECHNOLOGIES", "TECHNOLOGY", "ENTERPRISES", "PARTNERS", "ASSOCIATES", "PRECISION",
           "QUALITY", "NEW", "GREEN", "BLUE", "ROYAL", "PRIME", "ALLIANCE", "CONTINENTAL", "IMPACT",
           "PROFESSIONAL", "HOSPITALITY", "RESTAURANT", "HOTEL", "BANK", "AMERICA", "TARGET", "APPLE"}


CORP_WORDS = {"SERVICES", "SERVICE", "USA", "US", "AMERICA", "AMERICAS", "NORTH", "OPERATIONS", "MANUFACTURING",
              "STORES", "STORE", "RETAIL", "INTERNATIONAL", "GLOBAL", "ENTERPRISES", "BRANDS", "PRODUCTS",
              "TECHNOLOGIES", "SOLUTIONS", "DISTRIBUTION", "SALES", "WORLDWIDE", "LABS", "LABORATORIES",
              "FACILITY", "PLANT", "DIVISION", "SUBSIDIARY", "HOLDINGS", "INC", "CORP", "LLC"}


def norm(name):
    s = str(name).upper()
    s = re.sub(r"/[A-Z]{2,3}/?$", "", s)          # SEC tags like /DE/ or /NEW/
    s = s.replace("&", " AND ").replace(".", " ")
    s = re.sub(r"[^A-Z0-9 ]", " ", s)
    toks = s.split()
    while toks and toks[-1] in SUFFIX:
        toks.pop()
    while toks and toks[0] == "THE":
        toks.pop(0)
    return " ".join(toks)


def candidates(name):
    """The employer name plus the parts after 'dba' / 'a subsidiary of' / in brackets."""
    s = str(name).upper()
    out = [s]
    for sep in [r"\bD/?B/?A\b", r"\bA DIVISION OF\b", r"\bA SUBSIDIARY OF\b", r"\bSUBSIDIARY OF\b", r"\bF/?K/?A\b"]:
        parts = re.split(sep, s)
        if len(parts) > 1:
            out += [p for p in parts if p.strip()]
    out += re.findall(r"\(([^)]+)\)", s)
    return [norm(c) for c in out if norm(c)]


def sec_tickers(log):
    try:
        j = common.get_json("https://www.sec.gov/files/company_tickers_exchange.json", timeout=60)
        df = pd.DataFrame(j["data"], columns=j["fields"])
    except Exception as e:
        log.append({"step": "SEC ticker list", "ok": False, "note": str(e)[:150]})
        return pd.DataFrame(columns=["cik", "name", "ticker", "exchange", "key"])
    df = df[df["exchange"].fillna("").str.upper().isin(["NYSE", "NASDAQ", "CBOE", "NYSE AMERICAN", "NYSE ARCA"])]
    df["key"] = df["name"].map(norm)
    df = df[df["key"].str.len() > 1].drop_duplicates("cik").drop_duplicates("key")
    log.append({"step": "SEC ticker list", "ok": True, "note": f"{len(df):,} listed companies"})
    return df


class Matcher:
    def __init__(self, sec, cfg):
        self.by_key = {r.key: r for r in sec.itertuples()}
        self.by_ticker = {r.ticker: r for r in sec.itertuples()}
        firsts = sec["key"].str.split().str[0].value_counts()
        self.generic = GENERIC | set(firsts[firsts >= 3].index)
        self.aliases = [(re.compile(p), t) for p, t in cfg["aliases"].items()]
        self.blocks = [re.compile(p) for p in cfg["not_public"]]
        self.cache = {}

    def match(self, name):
        if name in self.cache:
            return self.cache[name]
        res = self._match(name)
        self.cache[name] = res
        return res

    def _match(self, name):
        up = str(name).upper().strip()
        if any(b.search(up) for b in self.blocks):
            return None
        for rx, t in self.aliases:
            if rx.search(up):
                r = self.by_ticker.get(t)
                return (t, r.name if r is not None else t, int(r.cik) if r is not None else None, "alias")
        best = None
        for cand in candidates(up):
            if cand in self.by_key:
                r = self.by_key[cand]
                return (r.ticker, r.name, int(r.cik), "exact")
            toks = cand.split()
            for n in range(len(toks) - 1, 0, -1):
                key = " ".join(toks[:n])
                r = self.by_key.get(key)
                if r is None:
                    continue
                # One-word names ("CEVA", "HELLO", "LION") match lots of unrelated employers,
                # so only accept them when the next word is a plain corporate word.
                if n == 1 and (len(key) < 4 or key in self.generic or toks[1] not in CORP_WORDS):
                    continue
                if best is None or n > best[0]:
                    best = (n, (r.ticker, r.name, int(r.cik), "starts with"))
                break
        return best[1] if best else None


# ---------------------------------------------------------------- 4. size and SEC checks

def employees(ticker):
    try:
        import yfinance as yf
        return float(yf.Ticker(ticker.replace(".", "-")).info.get("fullTimeEmployees") or "nan")
    except Exception:
        return float("nan")


def told_investors(cik, since):
    """Latest 8-K with item 2.05 (exit/disposal costs = restructuring) or 2.06 (impairment) since a date."""
    if not cik:
        return None
    try:
        j = common.get_json(f"https://data.sec.gov/submissions/CIK{int(cik):010d}.json", timeout=40)
        r = j["filings"]["recent"]
        for form, date, items in zip(r["form"], r["filingDate"], r.get("items", [""] * len(r["form"]))):
            if form.startswith("8-K") and date >= since and re.search(r"2\.0[56]", items or ""):
                return f"8-K {date} (item {items})"
        return ""
    except Exception:
        return None


# ---------------------------------------------------------------- 5. the report

def fmt_n(x):
    return "n/a" if x != x else f"{x:,.0f}"


def main():
    cfg = load()
    os.makedirs(OUT, exist_ok=True)
    log = []

    # 1-2: download and tidy every state
    states = all_states() if cfg.get("states", "all") == "all" else [s.lower() for s in cfg["states"]]
    states = [s for s in states if s not in set(cfg.get("skip_states") or [])]
    tmp = tempfile.mkdtemp()
    frames, state_status = [], {}
    with cf.ThreadPoolExecutor(int(cfg.get("parallel", 6))) as ex:
        futs = [ex.submit(scrape_state, s, f"{tmp}/data", f"{tmp}/cache", int(cfg.get("state_timeout_sec", 900)))
                for s in states]
        for fu in cf.as_completed(futs):
            st, path, note = fu.result()
            if not path and st in DIRECT:
                try:
                    os.makedirs(f"{tmp}/data", exist_ok=True)
                    path, note = direct_state(st, f"{tmp}/data"), "warn-scraper broke; our own Excel downloader worked"
                except Exception as e:
                    note += f"; own downloader also failed: {str(e)[:100]}"
            if not path:
                state_status[st] = f"failed: {note}"
                print(st, state_status[st], flush=True)
                continue
            try:
                df, cols = tidy(st, path)
                if df.empty:
                    state_status[st] = f"no company column in {cols[:8]}"
                    continue
                frames.append(df)
                last = df["notice_date"].max()
                state_status[st] = f"{note}, {len(df):,} notices, latest {last.date() if last == last else 'n/a'}"
                print(st, state_status[st], "| picked:", df.attrs.get("picked"), "| all columns:", cols, flush=True)
            except Exception as e:
                state_status[st] = f"could not read: {str(e)[:120]}"
    shutil.rmtree(tmp, ignore_errors=True)
    ok_states = sorted(s for s, v in state_status.items() if not v.startswith(("failed", "no company", "could")))
    log.append({"step": "states downloaded", "ok": bool(ok_states),
                "note": f"{len(ok_states)} of {len(states)} worked"})

    # Merge with the saved history (first_seen = the run that first saw a notice)
    path = f"{OUT}/notices.csv"
    old = pd.read_csv(path, dtype=str) if os.path.exists(path) else pd.DataFrame()
    new = pd.concat(frames, ignore_index=True) if frames else pd.DataFrame()
    keycols = ["state", "company", "notice_date", "place", "workers"]
    if len(new):
        new = new[new["notice_date"] >= TODAY - pd.Timedelta(days=int(cfg.get("keep_days", 760)))]
        new["notice_date"] = new["notice_date"].dt.strftime("%Y-%m-%d")
        new["effective_date"] = new["effective_date"].dt.strftime("%Y-%m-%d")
        new["workers"] = new["workers"].map(lambda x: "" if x != x else str(int(x)))
        new = new.astype(str).replace({"nan": "", "NaT": ""})
        new["first_seen"] = TODAY.strftime("%Y-%m-%d")
    all_ = pd.concat([old, new], ignore_index=True) if len(old) or len(new) else pd.DataFrame()
    if all_.empty:
        md = f"# WARN layoff notices: {common.today()}\n\nNo state could be downloaded this run.\n\n## Run status\n\n" + \
             "\n".join(f"- {k.upper()}: {v}" for k, v in sorted(state_status.items())) + "\n"
        open(f"{OUT}/LATEST.md", "w").write(md)
        print(md)
        sys.exit(1)
    all_ = all_.fillna("")
    all_ = all_.sort_values("first_seen").drop_duplicates(keycols, keep="first")
    all_ = all_[all_["notice_date"] >= (TODAY - pd.Timedelta(days=int(cfg.get("keep_days", 760)))).strftime("%Y-%m-%d")]
    all_.sort_values(["notice_date", "state", "company"], ascending=[False, True, True]).to_csv(path, index=False)

    d = all_.copy()
    d["nd"] = pd.to_datetime(d["notice_date"], errors="coerce")
    d["w"] = pd.to_numeric(d["workers"], errors="coerce")
    d["w"] = d["w"].where(d["w"] <= 20000).fillna(0)     # over 20,000 in one notice = a typo
    d["closure"] = d.apply(is_closure, axis=1)

    # 3: match
    sec = sec_tickers(log)
    m = Matcher(sec, cfg)
    hits = d["company"].map(m.match)
    d["ticker"] = hits.map(lambda h: h[0] if h else "")
    d["listed_name"] = hits.map(lambda h: h[1] if h else "")
    d["cik"] = hits.map(lambda h: h[2] if h else None)
    d["how"] = hits.map(lambda h: h[3] if h else "")
    pub = d[d["ticker"] != ""]
    pub[["state", "company", "notice_date", "effective_date", "workers", "place", "kind", "first_seen",
         "ticker", "listed_name", "how"]].sort_values("notice_date", ascending=False) \
        .to_csv(f"{OUT}/public_matches.csv", index=False)
    log.append({"step": "matched to tickers", "ok": True,
                "note": f"{pub['company'].nunique():,} employer names -> {pub['ticker'].nunique():,} listed companies"})

    new_cut = TODAY - pd.Timedelta(days=int(cfg.get("new_days", 45)))
    is_new = (d["first_seen"] == TODAY.strftime("%Y-%m-%d")) & (d["nd"] >= new_cut)
    first_run = old.empty
    if first_run:      # first run: everything is "first seen" today, so use the last 7 days of notices
        is_new = d["nd"] >= TODAY - pd.Timedelta(days=7)
    d["new"] = is_new
    focus = set(watchlist_tickers()) | {str(t).upper() for t in cfg.get("focus", [])}

    # 4: one row per listed company with notices in the last 90 days
    recent = d[(d["ticker"] != "") & (d["nd"] >= TODAY - pd.Timedelta(days=90))]
    rows = []
    for t, g in recent.groupby("ticker"):
        hist = d[(d["ticker"] == t)]
        prior_year = hist[(hist["nd"] < TODAY - pd.Timedelta(days=90)) & (hist["nd"] >= TODAY - pd.Timedelta(days=455))]
        new_rows = g[g["new"]]
        rows.append({"ticker": t, "name": g["listed_name"].iat[0], "cik": g["cik"].iat[0], "how": g["how"].iat[0],
                     "w90": g["w"].sum(), "n90": len(g), "states": ", ".join(sorted(g["state"].unique())),
                     "sites": "; ".join(sorted({p if re.search(rf"\b{s}\b", p) else f"{p} {s}" for p, s in zip(g["place"], g["state"]) if p})[:4]),
                     "closure": bool(g["closure"].any()), "w_new": new_rows["w"].sum(), "n_new": len(new_rows),
                     "prior_w": prior_year["w"].sum(), "first_in_year": prior_year.empty,
                     "names": "; ".join(sorted(g["company"].unique())[:2]), "latest": g["nd"].max()})
    co = pd.DataFrame(rows)
    if len(co):
        co = co.sort_values(["w_new", "w90"], ascending=False)
        # size vs workforce + told investors: only for names worth the lookups
        look = co[(co["n_new"] > 0) | co["ticker"].isin(focus)].head(60).index.union(co.head(25).index)
        co["emp"] = float("nan")
        co["sec"] = None
        since = (TODAY - pd.Timedelta(days=180)).strftime("%Y-%m-%d")
        for i in look:
            co.at[i, "emp"] = employees(co.at[i, "ticker"])
            co.at[i, "sec"] = told_investors(co.at[i, "cik"], since)
            time.sleep(0.25)
        co["pct"] = 100 * co["w90"] / co["emp"]

        def signs(r):
            s = []
            if r.closure:
                s.append("Site closure")
            if r.first_in_year:
                s.append("First WARN in 12 months")
            elif r.w90 >= 200 and r.w90 >= 3 * r.prior_w * 90 / 365:
                s.append("Surge vs last year's pace")
            if r.pct == r.pct and r.pct >= float(cfg.get("material_pct", 1.0)):
                s.append(f"Big: {r.pct:.1f}% of all staff")
            if r.sec == "":
                s.append("Not in SEC filings yet")
            elif r.sec:
                s.append("Company filed restructuring 8-K")
            if r.ticker in focus:
                s.append("Your name")
            return "; ".join(s)
        co["signs"] = co.apply(signs, axis=1)
    co.to_csv(f"{OUT}/companies_90d.csv", index=False) if len(co) else None

    # 5: report
    L = [f"# WARN layoff notices: {common.today()}\n",
         "State WARN Act notices (plant closings and mass layoffs, 60 days' notice required) from "
         f"{len(ok_states)} states, matched to listed companies. A notice names the site and headcount "
         "weeks before earnings; the strongest signal is a big notice the company hasn't told investors about yet.\n"]

    def table(df, title, note=""):
        L.append(f"\n## {title}\n")
        if note:
            L.append(note + "\n")
        if df.empty:
            L.append("None.")
            return
        L.append("| Ticker | Company | Workers (90d) | New this week | States | Sites | % of staff | Signs |\n"
                 "|---|---|---:|---:|---|---|---:|---|")
        for r in df.itertuples():
            pct = "" if r.pct != r.pct else ("<0.1%" if r.pct < 0.1 else f"{r.pct:.1f}%")
            nm = r.name if r.how != "starts with" else f"{r.name} (filed as {r.names.split(';')[0][:40]})"
            L.append(f"| [{r.ticker}](https://finance.yahoo.com/quote/{r.ticker}) | {nm} | {fmt_n(r.w90)} | "
                     f"{fmt_n(r.w_new) if r.n_new else ''} | {r.states} | {r.sites[:70]} | {pct} | {r.signs} |")

    if len(co):
        mine = co[co["ticker"].isin(focus)]
        table(mine, "Your names and their peers", "Watchlist tickers + the focus list in warn.yaml, last 90 days.")
        if mine.empty:
            L.append(f"(Checked: {', '.join(sorted(focus))}.)")
        newco = co[co["n_new"] > 0].head(30)
        table(newco, "Listed companies with new notices this week",
              "Sorted by workers in the new notices. 'Not in SEC filings yet' = no 8-K item 2.05/2.06 "
              "(restructuring or impairment) in the last 6 months: the market may not have this.")
        flagged = co[co["signs"].str.contains("Not in SEC filings yet") & (co["pct"] >= float(cfg.get("material_pct", 1.0)))]
        table(flagged.head(15), "Big layoffs not yet in SEC filings",
              "At least 1% of all staff in 90 days and no restructuring 8-K: the most 'unpriced' kind of notice.")
        closes = co[co["closure"]].sort_values("w90", ascending=False).head(15)
        table(closes, "Site closures at listed companies (last 90 days)")
        table(co.sort_values("w90", ascending=False).head(20), "Biggest listed-company layoffs, last 90 days")
    else:
        L.append("\nNo listed-company notices in the last 90 days (see Run status).")

    # Labor market read: all employers, not just listed ones
    L.append("\n## Labor market read (all employers)\n")
    L.append("WARN headcount leads jobless claims by a few weeks. Compare only states that downloaded both years.\n")
    w4 = d[d["nd"].between(TODAY - pd.Timedelta(days=28), TODAY)]
    w4ly = d[d["nd"].between(TODAY - pd.Timedelta(days=28 + 364), TODAY - pd.Timedelta(days=364))]
    both = sorted(set(w4["state"]) & set(w4ly["state"]))
    a, b = w4[w4["state"].isin(both)]["w"].sum(), w4ly[w4ly["state"].isin(both)]["w"].sum()
    chg = (a / b - 1) * 100 if b else float("nan")
    L.append(f"- Workers in WARN notices, last 4 weeks: {fmt_n(a)} vs {fmt_n(b)} a year ago "
             f"({'n/a' if chg != chg else f'{chg:+.0f}%'}) across {len(both)} states")
    L.append(f"- Share in listed companies: {100 * w4[w4['ticker'] != '']['w'].sum() / max(w4['w'].sum(), 1):.0f}%; "
             f"closures: {100 * w4[w4['closure']]['w'].sum() / max(w4['w'].sum(), 1):.0f}% of workers")
    st = w4.groupby("state")["w"].sum().sort_values(ascending=False).head(8)
    stly = w4ly.groupby("state")["w"].sum()
    if len(st):
        L.append("\n| State | Workers, last 4 weeks | Same 4 weeks last year |\n|---|---:|---:|")
        for s, v in st.items():
            L.append(f"| {s} | {fmt_n(v)} | {fmt_n(stly.get(s, float('nan')))} |")

    bad = [l for l in log if not l["ok"]]
    L.append("\n## Run status\n")
    L.append(f"{len(log) - len(bad)} steps worked, {len(bad)} failed." +
             "".join(f"\n- {l['step']}: {l['note']}" for l in log))
    failed = {k: v for k, v in state_status.items() if k not in ok_states}
    L.append(f"\nStates downloaded ({len(ok_states)}): {', '.join(s.upper() for s in ok_states)}")
    if failed:
        L.append(f"\nStates that failed this run ({len(failed)}):" +
                 "".join(f"\n- {k.upper()}: {v}" for k, v in sorted(failed.items())))
    L.append("\nMatching: 'alias' = warn.yaml list, 'exact' = same name as the SEC listing, 'starts with' = "
             "employer name begins with the listed company's name (check these; fix with aliases/not_public).")
    L.append("\nSources: state WARN pages via the free warn-scraper package (Big Local News, Stanford); "
             "SEC ticker list and filings; Yahoo Finance employee counts.")
    md = "\n".join(L) + "\n"
    with open(f"{OUT}/LATEST.md", "w") as f:
        f.write(md)
    print(md)


if __name__ == "__main__":
    main()
