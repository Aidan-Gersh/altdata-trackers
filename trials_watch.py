"""
trials_watch.py: the CLINICAL TRIAL REGISTRY tracker. Quiet edits to ClinicalTrials.gov
records (a swapped primary endpoint, a pushed-back finish date, a cut enrollment target, a
dropped dose arm, a trial suspended or stopped) for every listed drug and device company.

Why bother: US law makes sponsors update the registry within 30 days of a change, and
companies don't put out a press release for most edits. So the registry often shows a
problem weeks before an earnings call or 8-K does, and few investors read the diffs.

What it does, in plain English (Mondays on GitHub's free computers, no Claude credits, no key):
  1. Asks ClinicalTrials.gov (official API v2) for every company-sponsored interventional trial
     whose record was updated since the last run (usually 2,000-4,000 a week).
  2. Matches each sponsor to a listed stock (SEC's company list + aliases in trials.yaml, e.g.
     Genentech -> Roche, Janssen -> J&J).
  3. For the matched trials (your names first, then Phase 3, Phase 2, ...), pulls the version of
     the record from BEFORE the change out of the registry's own version history, and compares
     it field by field with today's version.
  4. Flags what matters, scores it (how bad x how late-stage x how small the company's pipeline
     is), checks the stock's move since the change vs the biotech index (XBI) and whether any SEC
     filing has named the trial ("quiet" = not yet).
Output: data/trials/LATEST.md + changes.csv (history). Settings: trials.yaml. Guide: TRIALS.md.

    python trials_watch.py            # normal run
    python trials_watch.py --offline  # rebuild the report from saved history only (no internet)
"""
from __future__ import annotations

import argparse
import csv
import datetime as dt
import difflib
import gzip
import html
import json
import os
import re
import sys
import time
from pathlib import Path

import requests
import yaml

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "data" / "trials"
CHANGES_CSV = OUT / "changes.csv"
STATE = OUT / "state.json"
SNAP = OUT / "snapshot.json.gz"           # fallback memory of key fields, if the history API fails
TODAY = dt.date.today()
API = "https://clinicaltrials.gov/api/v2/studies"
HIST = "https://clinicaltrials.gov/api/int/studies/"
UA = f"altdata-watchers trial registry tracker {os.environ.get('ALTDATA_CONTACT', 'student research')}"
SESSION = requests.Session()
SESSION.headers.update({"User-Agent": UA, "Accept": "application/json"})
ONLINE = True
DEBUG = os.environ.get("TRIALS_DEBUG") == "1"
_last_call = [0.0]
_dbg = [False]

COLS = ["run_date", "nct_id", "version", "changed_on", "ticker", "company", "sponsor", "role", "phase",
        "title", "acronym", "conditions", "status", "kinds", "detail", "before", "after", "why_stopped",
        "stop_reason", "score", "signs", "move", "xbi", "quiet", "pipeline_n"]


# ===========================================================================
# 1. Small helpers
# ===========================================================================
def clean(s):
    return re.sub(r"\s+", " ", html.unescape(str(s or ""))).strip()


def cell(s, n=120):
    s = clean(s).replace("|", "/")
    return s if len(s) <= n else s[: n - 1] + "…"


def num(x, default=None):
    try:
        v = float(x)
        return default if v != v else v
    except (TypeError, ValueError):
        return default


def read_csv(path):
    if not path.exists():
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def write_csv(path, cols, rows):
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        w.writeheader()
        w.writerows(rows)


def get_json(url, params=None, tries=3, gap=1.2, timeout=45):
    """GET with a polite pause between calls (ClinicalTrials.gov allows ~50 calls a minute)."""
    if not ONLINE:
        return None, "offline"
    err = ""
    for i in range(tries):
        wait = gap - (time.time() - _last_call[0])
        if wait > 0:
            time.sleep(wait)
        _last_call[0] = time.time()
        try:
            r = SESSION.get(url, params=params, timeout=timeout)
            if r.status_code in (429, 500, 502, 503, 504):
                err = f"HTTP {r.status_code}"
                time.sleep(8 * (i + 1))
                continue
            if r.status_code != 200:
                return None, f"HTTP {r.status_code}"
            return r.json(), ""
        except (requests.RequestException, ValueError) as e:
            err = type(e).__name__
            time.sleep(4)
    return None, err


def month(s):
    """'2027-06' or '2027-06-30' -> date(2027, 6, 1)."""
    m = re.match(r"(\d{4})-(\d{2})", str(s or ""))
    return dt.date(int(m.group(1)), int(m.group(2)), 1) if m else None


def months_between(a, b):
    a, b = month(a), month(b)
    if not a or not b:
        return None
    return (b.year - a.year) * 12 + (b.month - a.month)


# ===========================================================================
# 2. Sponsor names -> tickers
# ===========================================================================
SUFFIX = re.compile(r"\b(?:the|inc|incorporated|corp|corporation|co|company|ltd|limited|plc|holdings?|group|"
                    r"sa|nv|ag|se|llc|lp|gmbh|kk|a s|as|ab|asa|spa|bv|pty|usa|us|global|international|"
                    r"pharmaceuticals?|pharma|therapeutics|biosciences?|biotherapeutics|biopharma|"
                    r"class [ab]|common stock|adr|ads)\b")
TICKERS = {}          # ticker -> (cik, title)
NAME_TO_TICKER = {}


def norm(name):
    s = clean(name).lower().replace("&", " and ")
    s = re.sub(r"[^a-z0-9 ]", " ", s)
    s = SUFFIX.sub(" ", s)
    return re.sub(r"\s+", " ", s).strip()


def load_tickers():
    cache = OUT / "cache" / "company_tickers.json"
    data = None
    if cache.exists() and (time.time() - cache.stat().st_mtime) < 6 * 86400:
        data = json.loads(cache.read_text())
    elif ONLINE:
        try:
            r = SESSION.get("https://www.sec.gov/files/company_tickers.json", timeout=40,
                            headers={"User-Agent": sec_ua()})
            if r.status_code == 200:
                data = r.json()
                cache.parent.mkdir(parents=True, exist_ok=True)
                cache.write_text(json.dumps(data))
        except requests.RequestException:
            pass
    if data is None:      # SEC refused (no contact secret?): borrow another tracker's saved copy
        for c in [cache] + sorted(ROOT.glob("data/*/cache/company_tickers.json")):
            if c.exists():
                try:
                    data = json.loads(c.read_text())
                    print("company list from", c.relative_to(ROOT))
                    break
                except ValueError:
                    pass
    for v in (data or {}).values():
        t = v["ticker"].upper()
        TICKERS.setdefault(t, (int(v["cik_str"]), v["title"]))
        n = norm(v["title"])
        if n and n not in NAME_TO_TICKER:          # first listed = main share class
            NAME_TO_TICKER[n] = t
    return bool(data)


def sec_ua():
    try:
        from altdata import common
        return common.user_agent()
    except Exception:  # noqa: BLE001
        return UA


def word_in(words, text):
    return re.search(r"(?<![A-Za-z0-9])" + re.escape(words.lower()) + r"(?![A-Za-z0-9])", text.lower()) is not None


def match_sponsor(name, cfg):
    """Return (ticker, role, focus_entry). role = yours / peer / '' (any listed company)."""
    if not name:
        return "", "", None
    for f in cfg.get("focus", []):
        if any(word_in(m, name) for m in f.get("match", [])):
            return f["ticker"], f.get("role", "peer"), f
    for k, t in (cfg.get("aliases") or {}).items():
        if word_in(k, name):
            return t, "", None
    n = norm(name)
    if len(n) < 3:
        return "", "", None
    if n in NAME_TO_TICKER:
        return NAME_TO_TICKER[n], "", None
    words = n.split()
    for k in range(len(words) - 1, 0, -1):         # "acme bio oncology" -> "acme bio"
        cand = " ".join(words[:k])
        if len(cand) >= 6 and cand in NAME_TO_TICKER:
            return NAME_TO_TICKER[cand], "", None
    return "", "", None


def company_name(t):
    return TICKERS.get(t, (0, ""))[1] or t


# ===========================================================================
# 3. Reading a study record (same layout in the live API and the version history)
# ===========================================================================
def fields(study):
    """The handful of fields that move stocks, from one version of a record."""
    p = (study or {}).get("protocolSection") or {}
    idm, st = p.get("identificationModule", {}), p.get("statusModule", {})
    de, sp = p.get("designModule", {}), p.get("sponsorCollaboratorsModule", {})
    oc, ar = p.get("outcomesModule", {}), p.get("armsInterventionsModule", {})
    en = de.get("enrollmentInfo") or {}
    return {
        "nct_id": idm.get("nctId", ""),
        "title": idm.get("briefTitle", ""),
        "acronym": idm.get("acronym", ""),
        "status": st.get("overallStatus", ""),
        "why_stopped": st.get("whyStopped", ""),
        "pcd": (st.get("primaryCompletionDateStruct") or {}).get("date", ""),
        "cd": (st.get("completionDateStruct") or {}).get("date", ""),
        "start": (st.get("startDateStruct") or {}).get("date", ""),
        "updated": (st.get("lastUpdatePostDateStruct") or {}).get("date", ""),
        "first_posted": (st.get("studyFirstPostDateStruct") or {}).get("date", ""),
        "enroll": num(en.get("count")),
        "enroll_type": en.get("type", ""),
        "phases": de.get("phases") or [],
        "sponsor": (sp.get("leadSponsor") or {}).get("name", ""),
        "sponsor_class": (sp.get("leadSponsor") or {}).get("class", ""),
        "collaborators": [c.get("name", "") for c in sp.get("collaborators") or [] if c.get("class") == "INDUSTRY"],
        "primary": [{"measure": clean(o.get("measure")), "time": clean(o.get("timeFrame"))}
                    for o in oc.get("primaryOutcomes") or []],
        "secondary_n": len(oc.get("secondaryOutcomes") or []),
        "arms": [clean(a.get("label")) for a in ar.get("armGroups") or []],
        "conditions": (p.get("conditionsModule") or {}).get("conditions") or [],
        "has_results": bool((study or {}).get("hasResults")),
    }


PHASE_W = {"PHASE3": 3.0, "PHASE2": 2.0, "PHASE4": 1.0, "PHASE1": 1.0, "EARLY_PHASE1": 0.5, "NA": 1.5}
STATUS_TXT = {"RECRUITING": "Recruiting", "NOT_YET_RECRUITING": "Not yet recruiting", "ACTIVE_NOT_RECRUITING":
              "Active, not recruiting", "ENROLLING_BY_INVITATION": "Enrolling by invitation", "COMPLETED": "Completed",
              "TERMINATED": "Terminated", "SUSPENDED": "Suspended", "WITHDRAWN": "Withdrawn", "UNKNOWN": "Unknown"}


def phase_label(phases):
    ps = [p for p in phases if p]
    if not ps:
        return "n/a"
    if ps == ["NA"]:
        return "Device/NA"
    return "/".join(p.replace("EARLY_PHASE1", "Ph0").replace("PHASE", "Ph") for p in ps)


def phase_weight(phases):
    return max([PHASE_W.get(p, 1.0) for p in phases] or [1.0])


STOP_REASONS = [
    ("safety", r"safety|adverse|toxicit|death|serious|risk[- ]benefit|benefit[- ]risk|hepat|cardiac"),
    ("efficacy/futility", r"futil|efficac|lack of (?:benefit|effect|response)|did not meet|interim analys|"
                          r"unlikely to (?:meet|achieve|succeed)|primary endpoint|DSMB|data monitoring"),
    ("funding", r"fund|financ|cash|resources|bankrupt|insolven|wind[- ]?down|liquidat"),
    ("slow enrollment", r"enrol|recruit|accrual|feasib"),
    ("business/strategy", r"business|strateg|portfolio|commercial|prioriti|sponsor decision|company decision|"
                          r"development program|discontinu|acquisition|merger|license|partner"),
    ("regulatory", r"FDA|regulator|clinical hold|agency|EMA|protocol amend"),
]


def stop_reason(text):
    t = clean(text)
    if not t:
        return "no reason given"
    # "no safety concerns" / "not related to efficacy" must not count as safety / efficacy
    t = re.sub(r"\b(?:no|not|without|unrelated to|not related to|not due to|not based on)\s+(?:any\s+)?"
               r"(?:\w+\s+){0,2}?(?:safety|efficacy)\b[^.;,]*", " ", t, flags=re.I)
    for label, pat in STOP_REASONS:
        if re.search(pat, t, re.I):
            return label
    return "other"


def _n(s):
    return re.sub(r"[^a-z0-9]+", " ", s.lower()).strip()


def endpoint_change(old, new):
    """Compare primary outcomes. Returns (kind, detail) or None.
    kind: 'swapped' (a measure replaced/added/removed), 'wording' (small edits), 'timing' (time frame only)."""
    om = [_n(o["measure"]) for o in old]
    nm = [_n(o["measure"]) for o in new]
    if not om or not nm or om == nm:
        ot = {_n(o["measure"]): _n(o["time"]) for o in old}
        moved = [o for o in new if _n(o["measure"]) in ot and ot[_n(o["measure"])] != _n(o["time"])]
        if om and moved:
            o = moved[0]
            was = next(x["time"] for x in old if _n(x["measure"]) == _n(o["measure"]))
            return "timing", f"time frame of '{cell(o['measure'], 70)}' {cell(was, 50)} -> {cell(o['time'], 50)}"
        return None
    removed = [o for o in old if _n(o["measure"]) not in nm]
    added = [o for o in new if _n(o["measure"]) not in om]

    def close(a, pool):
        return max([difflib.SequenceMatcher(None, _n(a["measure"]), _n(b["measure"])).ratio() for b in pool] or [0])
    if removed and added and all(close(a, removed) >= 0.8 for a in added) and len(added) == len(removed):
        return "wording", f"'{cell(removed[0]['measure'], 80)}' -> '{cell(added[0]['measure'], 80)}'"
    parts = []
    if removed:
        parts.append("dropped: " + "; ".join(f"'{cell(o['measure'], 80)}'" for o in removed[:2]))
    if added:
        parts.append("new: " + "; ".join(f"'{cell(o['measure'], 80)}'" for o in added[:2]))
    return "swapped", " | ".join(parts)


def diff(old, new, cfg):
    """Every flag-worthy change between two versions. Returns a list of (kind, sign, points, detail, before, after)."""
    out = []
    os_, ns = old["status"], new["status"]
    if os_ != ns:
        if ns in ("TERMINATED", "SUSPENDED", "WITHDRAWN"):
            why = stop_reason(new["why_stopped"])
            pts = {"TERMINATED": 5, "SUSPENDED": 5, "WITHDRAWN": 3}[ns]
            if why in ("safety", "efficacy/futility"):
                pts += 2
            elif why == "funding":
                pts += 1
            out.append(("stopped", STATUS_TXT[ns], pts, f"{STATUS_TXT.get(os_, os_)} -> {STATUS_TXT[ns]}; "
                        f"reason: {why}" + (f" ('{cell(new['why_stopped'], 90)}')" if new["why_stopped"] else ""),
                        STATUS_TXT.get(os_, os_), STATUS_TXT[ns]))
        elif os_ == "SUSPENDED" and ns in ("RECRUITING", "ACTIVE_NOT_RECRUITING", "ENROLLING_BY_INVITATION"):
            out.append(("resumed", "Resumed after suspension", 2, f"Suspended -> {STATUS_TXT.get(ns, ns)}",
                        "Suspended", STATUS_TXT.get(ns, ns)))
        elif os_ == "RECRUITING" and ns == "ACTIVE_NOT_RECRUITING":
            target, gap = new["enroll"] or old["enroll"], months_between(TODAY.isoformat(), new["pcd"])
            if new["enroll_type"] == "ACTUAL" and old["enroll"] and new["enroll"] and new["enroll"] < 0.8 * old["enroll"]:
                out.append(("enrollment", "Recruitment closed short of target", 3,
                            f"stopped recruiting at {int(new['enroll'])} of {int(old['enroll'])} planned patients",
                            int(old["enroll"]), int(new["enroll"])))
            elif target:
                out.append(("milestone", "Enrollment complete", 1,
                            f"fully enrolled ({int(target)} patients)" + (f"; primary data due in ~{gap} months" if gap is not None and gap >= 0 else ""),
                            "Recruiting", "Active, not recruiting"))
        elif ns == "COMPLETED" and new["enroll_type"] == "ACTUAL" and old["enroll"] and new["enroll"] \
                and new["enroll"] < 0.7 * old["enroll"]:
            out.append(("enrollment", "Finished under-enrolled", 3,
                        f"completed with {int(new['enroll'])} of {int(old['enroll'])} planned patients",
                        int(old["enroll"]), int(new["enroll"])))
    # primary endpoint
    ec = endpoint_change(old["primary"], new["primary"])
    if ec:
        kind, detail = ec
        if kind == "wording":          # small rewording: housekeeping, not worth a flag
            ec = None
    if ec:
        kind, detail = ec
        pts = {"swapped": 4, "timing": 2}[kind]
        sign = {"swapped": "Primary endpoint changed", "timing": "Endpoint timing changed",
                "wording": "Endpoint wording edited"}[kind]
        ob = "; ".join(o["measure"] for o in old["primary"])
        nb = "; ".join(o["measure"] for o in new["primary"])
        out.append(("endpoint", sign, pts, detail, ob, nb))
    # primary completion date
    mv = months_between(old["pcd"], new["pcd"])
    if mv is not None and ns not in ("TERMINATED", "WITHDRAWN"):
        if mv >= 6:
            out.append(("delay", "Delay 6+ months", 3, f"primary completion {old['pcd']} -> {new['pcd']} (+{mv} months)",
                        old["pcd"], new["pcd"]))
        elif mv >= cfg.get("min_delay_months", 3):
            out.append(("delay", "Delay 3-6 months", 2, f"primary completion {old['pcd']} -> {new['pcd']} (+{mv} months)",
                        old["pcd"], new["pcd"]))
        elif mv <= -3:
            out.append(("delay", "Pulled forward", 1, f"primary completion {old['pcd']} -> {new['pcd']} ({mv} months)",
                        old["pcd"], new["pcd"]))
    # target enrollment (only while it is still a target)
    oe, ne = old["enroll"], new["enroll"]
    if oe and ne and new["enroll_type"] != "ACTUAL" and old["enroll_type"] != "ACTUAL" and oe >= 10:
        ch = (ne - oe) / oe * 100
        if ch <= -cfg.get("enroll_cut_pct", 20):
            out.append(("enrollment", "Enrollment target cut", 3, f"target {int(oe)} -> {int(ne)} patients ({ch:+.0f}%)",
                        int(oe), int(ne)))
        elif ch >= cfg.get("enroll_raise_pct", 25):
            out.append(("enrollment", "Enrollment target raised", 2, f"target {int(oe)} -> {int(ne)} patients ({ch:+.0f}%)",
                        int(oe), int(ne)))
    # arms
    oa, na = {_n(a) for a in old["arms"] if a}, {_n(a) for a in new["arms"] if a}
    gone = [a for a in old["arms"] if _n(a) not in na]
    if oa and na and gone and len(na) < len(oa):
        out.append(("arms", "Arm dropped", 3, "removed: " + "; ".join(f"'{cell(a, 60)}'" for a in gone[:3]),
                    len(oa), len(na)))
    # phase
    if old["phases"] and new["phases"] and old["phases"] != new["phases"]:
        out.append(("phase", "Phase changed", 2, f"{phase_label(old['phases'])} -> {phase_label(new['phases'])}",
                    phase_label(old["phases"]), phase_label(new["phases"])))
    # results
    if new["has_results"] and not old["has_results"]:
        out.append(("results", "Results posted", 1, "results posted to the registry", "", ""))
    return out


# ===========================================================================
# 4. Fetching
# ===========================================================================
def updated_studies(since, cfg):
    """Every industry-sponsored interventional trial whose record was posted as updated since `since`."""
    adv = (f"AREA[LastUpdatePostDate]RANGE[{since.isoformat()},MAX] AND AREA[LeadSponsorClass]INDUSTRY "
           f"AND AREA[StudyType]INTERVENTIONAL")
    for query in (adv, f"AREA[LastUpdatePostDate]RANGE[{since.isoformat()},MAX]"):   # 2nd = plainer fallback
        params = {"filter.advanced": query, "pageSize": 1000, "countTotal": "true", "format": "json"}
        out, token, err = [], None, ""
        for _ in range(40):
            if token:
                params["pageToken"] = token
            data, err = get_json(API, params)
            if data is None:
                break
            out.extend(data.get("studies") or [])
            token = data.get("nextPageToken")
            if not token:
                break
        if DEBUG:
            print("search:", query, "->", len(out), "studies", err)
        if out:
            def keep(s):
                p = s.get("protocolSection") or {}
                return ((p.get("sponsorCollaboratorsModule") or {}).get("leadSponsor") or {}).get("class") == "INDUSTRY" \
                    and (p.get("designModule") or {}).get("studyType") == "INTERVENTIONAL"
            return [s for s in out if keep(s)], err
    return [], err


def history_index(nct):
    data, err = get_json(HIST + nct, {"history": "true"})
    if data is None:
        return None, err
    ch = ((data.get("history") or {}).get("changes")) or []
    if DEBUG and not _dbg[0]:
        _dbg[0] = True
        print("history keys:", list(data.keys())[:10], "| first change:", ch[:1], "| last:", ch[-1:])
    return ch, ""


def history_version(nct, v):
    data, err = get_json(f"{HIST}{nct}/history/{v}")
    if data is None:
        return None, err
    return data.get("study") or data, ""


def previous_version(nct, since):
    """The last version of the record posted BEFORE `since`. ('new', None) if the trial is brand new."""
    changes, err = history_index(nct)
    if changes is None:
        return "error", err
    # 'date' is when the sponsor submitted the edit; it is posted publicly a few days later, so look
    # back an extra 10 days. A change already flagged in an earlier week is dropped later (merge()).
    cut = (since - dt.timedelta(days=10)).isoformat()
    before = [c for c in changes if str(c.get("date", ""))[:10] < cut]
    if not before:
        return "new", None
    v = max(before, key=lambda c: int(c.get("version", 0)))
    after = [c for c in changes if int(c.get("version", 0)) > int(v.get("version", 0))]
    study, err = history_version(nct, v.get("version"))
    if study is None:
        return "error", err
    return "ok", (fields(study), v, after)


def pipeline_size(sponsor):
    """How many active trials the sponsor runs (small = each trial matters more to the stock)."""
    data, _ = get_json(API, {"query.lead": sponsor, "countTotal": "true", "pageSize": 1, "fields": "NCTId",
                             "filter.overallStatus": "RECRUITING,ACTIVE_NOT_RECRUITING,NOT_YET_RECRUITING,ENROLLING_BY_INVITATION"})
    return int(data.get("totalCount") or 0) if data else None


def sec_mentions(t, terms, days=45):
    """Has any SEC filing by this company named the trial (NCT number or acronym) lately?"""
    cik = TICKERS.get(t, (0, ""))[0]
    if not cik or not ONLINE:
        return None
    q = " OR ".join(f'"{x}"' for x in terms if x and len(x) >= 3)
    if not q:
        return None
    try:
        r = SESSION.get("https://efts.sec.gov/LATEST/search-index",
                        params={"q": q, "ciks": str(cik).zfill(10), "dateRange": "custom",
                                "startdt": (TODAY - dt.timedelta(days=days)).isoformat(), "enddt": TODAY.isoformat()},
                        headers={"User-Agent": sec_ua()}, timeout=30)
        time.sleep(0.3)
        if r.status_code != 200:
            return None
        return int(((r.json().get("hits") or {}).get("total") or {}).get("value") or 0)
    except (requests.RequestException, ValueError):
        return None


def stock_moves(rows):
    """% move of each stock since its change date, and XBI (biotech index) over the same days."""
    tick = sorted({r["ticker"] for r in rows if r["ticker"] in TICKERS})
    if not tick or not ONLINE:
        return {}
    try:
        import yfinance as yf
        px = yf.download(tick + ["XBI"], period="3mo", progress=False, auto_adjust=True)["Close"]
    except Exception as e:  # noqa: BLE001 - prices are a nice-to-have
        print("prices failed:", e)
        return {}
    out = {}
    for r in rows:
        t, d = r["ticker"], r["changed_on"]
        if t not in getattr(px, "columns", []) or not d:
            continue
        s, x = px[t].dropna(), px["XBI"].dropna()
        s0, x0 = s[s.index < str(d)], x[x.index < str(d)]
        if s0.empty or x0.empty or s.empty:
            continue
        out[(t, d)] = (round((s.iloc[-1] / s0.iloc[-1] - 1) * 100, 1), round((x.iloc[-1] / x0.iloc[-1] - 1) * 100, 1))
    return out


# ===========================================================================
# 5. Fallback snapshot (used only when the version history can't be read)
# ===========================================================================
def load_snap():
    if SNAP.exists():
        try:
            return json.loads(gzip.decompress(SNAP.read_bytes()))
        except (OSError, ValueError):
            pass
    return {}


def save_snap(snap):
    keep = {k: v for k, v in snap.items() if v.get("updated", "") >= (TODAY - dt.timedelta(days=900)).isoformat()}
    SNAP.parent.mkdir(parents=True, exist_ok=True)
    SNAP.write_bytes(gzip.compress(json.dumps(keep, separators=(",", ":"), sort_keys=True).encode(), mtime=0))


# ===========================================================================
# 6. The run
# ===========================================================================
def load_cfg():
    return yaml.safe_load((ROOT / "trials.yaml").read_text()) or {}


def window_start(cfg):
    st = json.loads(STATE.read_text()) if STATE.exists() else {}
    last = st.get("last_run")
    if last:
        d = dt.date.fromisoformat(last)
        return max(d, TODAY - dt.timedelta(days=21))
    return TODAY - dt.timedelta(days=int(cfg.get("lookback_days", 8)))


def collect(cfg, status):
    since = window_start(cfg)
    status["since"] = since.isoformat()
    studies, err = updated_studies(since, cfg)
    status["updated"] = len(studies)
    if not studies:
        status["errors"].append(f"ClinicalTrials.gov search failed: {err or 'no studies'}")
        return [], since
    skip = set(cfg.get("skip_phases") or [])
    cand = []
    for s in studies:
        f = fields(s)
        if f["phases"] and set(f["phases"]) <= skip:
            continue
        t, role, fo = match_sponsor(f["sponsor"], cfg)
        partner = False
        if not t:
            for c in f["collaborators"]:
                t, role, fo = match_sponsor(c, cfg)
                if t:
                    partner = True
                    break
        if not t:
            continue
        rank = (0 if role == "yours" else 1 if role == "peer" else 2, -phase_weight(f["phases"]), -(f["enroll"] or 0))
        cand.append((rank, f, t, role, fo, partner))
    cand.sort(key=lambda c: c[0])
    status["matched"] = len(cand)
    status["companies"] = len({c[2] for c in cand})
    limit = int(cfg.get("max_history", 650))
    snap = load_snap()
    found, hist_fail = [], 0
    for i, (rank, f, t, role, fo, partner) in enumerate(cand):
        if i >= limit and rank[0] == 2:
            status["skipped"] += 1
            continue
        state, res = previous_version(f["nct_id"], since)
        if state == "error":
            hist_fail += 1
            prev = snap.get(f["nct_id"])
            if not prev:
                continue
            old, ver, changed_on = prev, "?", f["updated"]
        elif state == "new":
            snap[f["nct_id"]] = f
            if PHASE_W.get((f["phases"] or ["NA"])[-1], 1) >= 3 and f["status"] not in ("WITHDRAWN",):
                found.append(make_row(f, t, role, fo, partner, [("new", "New Phase 3", 1,
                                       f"new Phase 3 trial: {cell(', '.join(f['conditions'][:2]), 80)}; "
                                       f"{int(f['enroll'] or 0)} patients; primary data {f['pcd'] or '?'}", "", "")],
                                       "0", f["first_posted"] or f["updated"]))
            continue
        else:
            old, v, after = res
            ver = str(after[-1].get("version")) if after else str(v.get("version"))
            changed_on = str(after[0].get("date", ""))[:10] if after else f["updated"]
        snap[f["nct_id"]] = f
        flags = diff(old, f, cfg)
        if flags:
            found.append(make_row(f, t, role, fo, partner, flags, ver, changed_on))
        if DEBUG and i < 3:
            print("debug", f["nct_id"], state, flags)
        if (i + 1) % 100 == 0:
            print(f"  ...{i + 1} of {min(len(cand), limit)} trials checked, {len(found)} flagged")
    status["checked"] = len(cand) - status["skipped"]
    status["history_failures"] = hist_fail
    if hist_fail and hist_fail > 0.5 * max(1, status["checked"]):
        status["errors"].append(f"version history unreadable for {hist_fail} trials (used the saved snapshot instead)")
    save_snap(snap)
    return found, since


def make_row(f, t, role, fo, partner, flags, ver, changed_on):
    pts = sum(p for _, _, p, _, _, _ in flags)
    signs = [s for _, s, _, _, _, _ in flags]
    if role == "yours":
        signs.append("Your name")
    elif role == "peer":
        signs.append(f"Peer of {fo.get('of', 'your name')}")
    if partner:
        signs.append("Partner trial")
    stopped = [fl for fl in flags if fl[0] == "stopped"]
    return {
        "run_date": TODAY.isoformat(), "nct_id": f["nct_id"], "version": ver, "changed_on": changed_on,
        "ticker": t, "company": company_name(t), "sponsor": f["sponsor"], "role": role or ("partner" if partner else ""),
        "phase": phase_label(f["phases"]), "title": f["title"], "acronym": f["acronym"],
        "conditions": "; ".join(f["conditions"][:3]), "status": STATUS_TXT.get(f["status"], f["status"]),
        "kinds": ";".join(k for k, _, _, _, _, _ in flags), "detail": " || ".join(d for _, _, _, d, _, _ in flags),
        "before": " || ".join(str(b) for _, _, _, _, b, _ in flags), "after": " || ".join(str(a) for _, _, _, _, _, a in flags),
        "why_stopped": f["why_stopped"], "stop_reason": stop_reason(f["why_stopped"]) if stopped else "",
        "score": round(pts * phase_weight(f["phases"]), 1), "signs": "; ".join(signs),
        "move": "", "xbi": "", "quiet": "", "pipeline_n": "",
    }


def enrich(rows, cfg, status):
    """Pipeline size, stock move vs XBI and the 'quiet' check, for the rows worth it."""
    rows.sort(key=lambda r: -num(r["score"], 0))
    sizes = {}
    for r in rows[:150]:
        if r["sponsor"] not in sizes:
            sizes[r["sponsor"]] = pipeline_size(r["sponsor"])
        n = sizes[r["sponsor"]]
        if n is not None:
            r["pipeline_n"] = n
            if 0 < n <= 8 and num(r["score"], 0) >= 6:
                r["signs"] += "; Pipeline-concentrated"
                r["score"] = round(num(r["score"], 0) * 1.5, 1)
    moves = stock_moves(rows[:200])
    for r in rows:
        m = moves.get((r["ticker"], r["changed_on"]))
        if m:
            r["move"], r["xbi"] = m
    n_q = 0
    for r in sorted(rows, key=lambda r: -num(r["score"], 0)):
        if n_q >= int(cfg.get("quiet_check", 40)) or num(r["score"], 0) < 6 or "new" == r["kinds"]:
            continue
        hits = sec_mentions(r["ticker"], [r["nct_id"], r["acronym"]])
        n_q += 1
        if hits is None:
            continue
        r["quiet"] = "yes" if hits == 0 else "no"
        if hits == 0:
            r["signs"] += "; Quiet (no SEC filing names it)"
        mv, xb = num(r["move"]), num(r["xbi"])
        if hits == 0 and mv is not None and xb is not None and abs(mv - xb) < 5:
            r["signs"] += "; Stock hasn't reacted"
    rows.sort(key=lambda r: -num(r["score"], 0))


def merge(found):
    old = read_csv(CHANGES_CSV)
    seen = {(r["nct_id"], r["version"], r["kinds"]) for r in old}
    new = [r for r in found if (r["nct_id"], r["version"], r["kinds"]) not in seen]
    old = [r for r in old if r.get("run_date", "") >= (TODAY - dt.timedelta(days=730)).isoformat()]
    write_csv(CHANGES_CSV, COLS, old + new)
    return new


# ===========================================================================
# 7. The report
# ===========================================================================
def yahoo(t):
    return f"[{t}](https://finance.yahoo.com/quote/{t})" if t in TICKERS or "." in t else t


def trial_link(r):
    name = r["acronym"] or cell(r["title"], 45)
    return f"[{cell(name, 45)}](https://clinicaltrials.gov/study/{r['nct_id']}?tab=history)"


def rel(r):
    mv, xb = num(r.get("move")), num(r.get("xbi"))
    if mv is None:
        return ""
    return f"{mv:+.0f}% (XBI {xb:+.0f}%)" if xb is not None else f"{mv:+.0f}%"


HEAD = "| Ticker | Company | Trial | Phase | What changed | Since change | Signs |\n|---|---|---|---|---|---|---|"


def row_md(r, detail_n=150):
    return (f"| {yahoo(r['ticker'])} | {cell(r['company'], 30)} | {trial_link(r)} | {r['phase']} | "
            f"{cell(r['detail'], detail_n)} | {rel(r)} | {cell(r['signs'], 120)} |")


def table(rows, limit, detail_n=150):
    if not rows:
        return "_None this week._\n"
    return HEAD + "\n" + "\n".join(row_md(r, detail_n) for r in rows[:limit]) + "\n"


def has(r, *kinds):
    ks = set(r["kinds"].split(";"))
    return any(k in ks for k in kinds)


def report(this_week, history, status, cfg):
    L = [f"# Clinical trial registry changes: {TODAY.isoformat()}", "",
         "Quiet edits to ClinicalTrials.gov records by listed drug and device companies, found by comparing each "
         "trial's record with its own previous version: swapped primary endpoints, pushed-back finish dates, cut or "
         "raised enrollment targets, dropped dose arms, and trials suspended, stopped or withdrawn. Companies must update "
         "the registry within 30 days of a change but rarely announce it, so the registry can lead the press release.", ""]
    L.append(f"Records updated since {status.get('since')}: **{status.get('updated', 0):,}** industry trials; "
             f"**{status.get('matched', 0):,}** matched to **{status.get('companies', 0)}** listed companies; "
             f"**{status.get('checked', 0):,}** compared with their previous version; **{len(this_week)}** flagged.")
    if status.get("skipped"):
        L.append(f"({status['skipped']} lower-priority trials not compared this week: raise `max_history` in trials.yaml.)")
    for e in status.get("errors", []):
        L.append(f"\n> Problem this run: {e}")
    L.append("")
    rows = [r for r in this_week if r["kinds"] != "new"]
    mine = [r for r in this_week if r["role"] in ("yours", "peer")]
    L += ["## Your names and peers", "",
          "Insulet and its pump/CGM peers, plus the GLP-1 makers (trials there change how many people end up on pumps). "
          "Edit the list in trials.yaml (`focus`).", "", table(mine, 15)]
    L += ["## Biggest changes this week", "",
          "Scored by how bad the change usually is x how late-stage the trial is (x1.5 when the company runs 8 or fewer "
          "active trials). 'Since change' = the stock's move since the edit was posted, with the biotech index (XBI) "
          "over the same days.", "", table([r for r in rows if num(r["score"], 0) >= 4], 20)]
    stopped = [r for r in rows if has(r, "stopped")]
    L += ["## Trials stopped, suspended or withdrawn", "",
          "The sponsor's own reason is sorted into safety, efficacy/futility, funding, slow enrollment or business. "
          "Safety and futility are about the drug; funding is about the company (a restructuring tell).", "",
          table(stopped, 15, 200)]
    ep = [r for r in rows if has(r, "endpoint") and ("Primary endpoint changed" in r["signs"] or "Endpoint timing changed" in r["signs"])]
    L += ["## Primary endpoint changes", "",
          "A changed primary endpoint mid-trial is the classic tell that the original one wasn't going to hit. "
          "Click the trial (opens the registry's history tab, where you can compare versions).", "", table(ep, 15, 260)]
    dl = [r for r in rows if has(r, "delay")]
    L += ["## Delays and pull-forwards", "", table(dl, 15)]
    en = [r for r in rows if has(r, "enrollment", "arms", "phase")]
    L += ["## Enrollment, arm and phase changes", "",
          "A raised target after an interim look often means the drug works less well than planned (a sample-size "
          "re-estimate); a cut target or short close means patients are hard to find or money is short.", "", table(en, 15)]
    # companies with several flags this week
    by = {}
    for r in rows:
        by.setdefault(r["ticker"], []).append(r)
    multi = sorted([(t, rs) for t, rs in by.items() if len(rs) >= 3], key=lambda x: -sum(num(r["score"], 0) for r in x[1]))
    L += ["## Companies with several changes", ""]
    if multi:
        L += ["| Ticker | Company | Changes | Kinds |", "|---|---|---:|---|"]
        for t, rs in multi[:12]:
            kinds = sorted({s.strip() for r in rs for s in r["signs"].split(";") if s.strip() and not s.startswith(("Peer", "Your", "Quiet", "Stock"))})
            L.append(f"| {yahoo(t)} | {cell(rs[0]['company'], 30)} | {len(rs)} | {cell(', '.join(kinds), 150)} |")
        L.append("")
    else:
        L += ["_None this week._", ""]
    newp3 = [r for r in this_week if r["kinds"] == "new"]
    L += ["## New Phase 3 trials", "", table(newp3, 12)]
    # 12-week context
    cutoff = (TODAY - dt.timedelta(days=84)).isoformat()
    recent = [r for r in history if r.get("run_date", "") >= cutoff and r["kinds"] != "new"]
    if recent:
        cnt = {}
        for r in recent:
            cnt[r["ticker"]] = cnt.get(r["ticker"], 0) + 1
        top = sorted(cnt.items(), key=lambda x: -x[1])[:10]
        L += ["## Last 12 weeks", "", "Most flagged companies: " + ", ".join(f"{yahoo(t)} ({n})" for t, n in top), ""]
    L += ["## Notes", "",
          "- Source: ClinicalTrials.gov API v2 (updated records) and the registry's version history "
          "(the same data as each trial's 'History of Changes' tab). Free, no key.",
          "- 'Quiet' = no SEC filing by the company in the last 45 days names the trial's NCT number or acronym "
          "(SEC full-text search). Big pharma rarely names trials in filings, so 'quiet' matters most for small biotechs.",
          "- Sponsors are matched to tickers by name; subsidiaries and foreign parents are in trials.yaml `aliases`. "
          "A wrong match is possible for generic names: check the sponsor column in changes.csv.",
          "- History: data/trials/changes.csv (one row per flagged change, kept 2 years).", ""]
    return "\n".join(L)


def add_why(md):
    try:
        import why
        rules = why.load_rules()
        return why.insert(md, why.explain("trials", md, rules))
    except Exception as e:  # noqa: BLE001 - hq.yml adds the box later anyway
        print("why box skipped:", e)
        return md


def main(argv=None):
    global ONLINE
    ap = argparse.ArgumentParser()
    ap.add_argument("--offline", action="store_true")
    a = ap.parse_args(argv)
    ONLINE = not a.offline
    cfg = load_cfg()
    OUT.mkdir(parents=True, exist_ok=True)
    status = {"errors": [], "skipped": 0}
    load_tickers()
    if ONLINE:
        found, since = collect(cfg, status)
        enrich(found, cfg, status)
        new = merge(found)
        this_week = new                  # only changes not reported in an earlier week
        print(f"{len(found)} flagged ({len(new)} not seen before)")
        if not status["errors"] or found:
            STATE.write_text(json.dumps({"last_run": TODAY.isoformat(), "status": status}, indent=1))
    else:
        hist = read_csv(CHANGES_CSV)
        last = max((r["run_date"] for r in hist), default="")
        this_week = [r for r in hist if r["run_date"] == last]
        st = json.loads(STATE.read_text()).get("status", {}) if STATE.exists() else {}
        status.update(st)
        status["errors"] = st.get("errors", [])
    md = report(this_week, read_csv(CHANGES_CSV), status, cfg)
    (OUT / "LATEST.md").write_text(add_why(md), encoding="utf-8")
    print((OUT / "LATEST.md").read_text()[:1500])
    return 0 if (this_week or not status["errors"]) else 1


if __name__ == "__main__":
    sys.exit(main())
