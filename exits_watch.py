"""
exits_watch.py: the weekly EXIT-SIGN tracker. Guide: EXITS.md. Settings: exits.yaml.

WHAT IT DOES, in plain words
    When a company's numbers are about to go wrong, the people closest to the numbers often
    leave first, or the numbers simply can't be produced on time. This script finds those
    moments in SEC filings every Monday, READS each filing, and grades how worrying it is:

      * Finance or legal chief left (8-K Item 5.02): CFO, chief accounting officer, controller,
        treasurer, general counsel. Worse if "effective immediately", fired, no successor or only
        an interim one, no "not the result of any disagreement" line, a short tenure, or it
        happened after a quarter ended but BEFORE that quarter's report was filed.
      * Director quit over a disagreement (Item 5.02(a)): rare and serious.
      * Auditor fired or quit (Item 4.01): worse if the auditor quit, a Big 4 firm was replaced
        by a small one, or the filing mentions disagreements / reportable events / weaknesses.
      * Past numbers can't be trusted (Item 4.02): worse if the AUDITOR told the company.
      * Report filed late (NT 10-K / NT 10-Q): graded by the REASON given (restatement or
        investigation >> auditor needs time >> controls >> impairment >> "systems / routine").
        Worse for repeat late filers and when the company warns results will change a lot.
      * Fiscal year change (Item 5.03) and segment changes: usually harmless on their own, but
        they break year-over-year comparisons, so they matter inside a chain.
    Then it links each company's signs over the last ~6 months into an EXIT CHAIN (e.g. CFO leaves
    -> late 10-Q -> auditor change). Chains are the strongest version of the signal.

OUTPUT (data/exits/)
    LATEST.md            this week's report (read this first)
    events.csv           every graded event (kept ~13 months, used to build chains)
    chains_latest.csv    companies ranked by chain score
    reports/<date>.md    past weeks
    run_log.csv          which searches worked (PASS) or broke (FAIL)

No Claude credits, no API keys (just the ALTDATA_CONTACT name + email the SEC asks for).
    python exits_watch.py              # normal weekly run
    python exits_watch.py --days 60    # look back further (good first run)
"""
import argparse
import datetime as dt
import os
import re
import time
import traceback

import pandas as pd
import yaml

from altdata import common

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "data", "exits")
EFTS = "https://efts.sec.gov/LATEST/search-index"
TODAY = dt.date.today()
STATUS = []
EV_COLS = ["filed", "cik", "ticker", "company", "public_float", "kind", "label", "severity", "role",
           "tags", "quote", "form", "accession", "url"]


def log(check, ok, note):
    STATUS.append(dict(run_date=TODAY.isoformat(), check=check, status="PASS" if ok else "FAIL", note=str(note)[:300]))
    print(f"[{'PASS' if ok else 'FAIL'}] {check}: {note}")


def load_cfg():
    with open(os.path.join(ROOT, "exits.yaml")) as f:
        return yaml.safe_load(f)


# ---------------------------------------------------------------------------
# Text helpers (pure functions: tested offline in examples/test_exits.py)
# ---------------------------------------------------------------------------
def clean(text):
    return re.sub(r"[ \t\xa0]+", " ", text or "")


def sentences(text):
    out = []
    for para in clean(text).split("\n"):
        para = para.strip()
        if para:
            out += re.split(r"(?<=[.;])\s+(?=[A-Z(\"“])", para)
    return [s.strip() for s in out if 20 <= len(s.strip()) <= 900]


def item_section(text, item):
    """The part of an 8-K under 'Item 5.02' (etc.) up to the next Item or the signatures."""
    t = clean(text)
    starts = [m.start() for m in re.finditer(rf"Item\s*{re.escape(item)}", t, re.I)]
    if not starts:
        return t
    best = ""
    for s in starts:
        m = re.search(r"\n\s*(Item\s*\d+\.\d\d|SIGNATURES?\b)", t[s + 10:], re.I)
        chunk = t[s: s + 10 + m.start()] if m else t[s:]
        if len(chunk) > len(best):
            best = chunk
    return best if len(best) > 80 else t


def short(s, n=280):
    s = re.sub(r"\s+", " ", s or "").strip().replace("|", "/")
    return s if len(s) <= n else s[: n - 3] + "..."


ROLES = [   # (role, regex, base points)
    ("CFO", r"chief financial officer|principal financial officer|\bCFO\b", 3),
    ("Chief accounting officer", r"chief accounting officer|principal accounting officer|\bCAO\b", 3),
    ("Controller", r"\bcontroller\b", 2),
    ("General counsel", r"general counsel|chief legal officer", 2),
    ("Treasurer", r"\btreasurer\b", 1),
]
LEAVE = r"(resign|step(ped|s|ping)? down|depart|terminat|separat|retire|will leave|cease[ds]? (to serve|serving)|no longer serv|transition(ed|ing)? out)"
OLD_CAREER = r"\b(19\d\d|200\d|201\d)\b"
MERGER = r"(Merger Agreement|Effective Time|consummation of the (merger|acquisition)|(closing|completion) of the (merger|acquisition|transaction)|in connection with the (merger|acquisition|closing))"
NO_DISAGREE = r"\b(not|no|without|never)\b[^.]{0,40}disagreement"


APPOINT = r"(appoint|name[ds]? |promot|elect|hire|succeed|will (serve|become)|to serve as|assume)"


def role_leaving(s, rx):
    """True if THIS role's holder is the one leaving: a leave-word within ~80 characters of the role
    title, with no appointment word in between (so "after Mr. X's resignation, the Board appointed
    the CFO as CEO" is not a CFO exit)."""
    for m in re.finditer(rx, s, re.I):
        a, b = m.start(), m.end()
        before, after = s[max(0, a - 90):a], s[b:b + 90]
        lb = list(re.finditer(LEAVE, before, re.I))
        if lb and not re.search(APPOINT, before[lb[-1].end():], re.I) and not re.search(APPOINT + r"[^.]{0,40}$", before, re.I):
            return True
        la = re.search(LEAVE, after, re.I)
        if la and not re.search(APPOINT, after[:la.start()], re.I) and not re.search(APPOINT + r"[^.]{0,60}$", before, re.I):
            return True
    return False


def grade_finance_exit(text):
    """Read an Item 5.02 8-K. Returns None when no finance/legal officer is actually leaving."""
    sec = item_section(text, "5.02")
    sents = sentences(sec)
    role, base, hit = None, 0, None
    for r, rx, b in ROLES:
        for s in sents:
            if not re.search(rx, s, re.I) or re.search(OLD_CAREER, s) or re.search(MERGER, s, re.I) \
                    or re.search(r"(in the event|severance plan|award agreement)", s, re.I):
                continue
            if role_leaving(s, rx):
                role, base, hit = r, b, s
                break
        if role:
            break
    if not role:
        return None
    if re.search(r"(interim|acting)\W{0,3}[^.]{0,25}(" + dict((r, x) for r, x, _ in ROLES)[role] + r")|(" +
                 dict((r, x) for r, x, _ in ROLES)[role] + r")\s*\(interim\)", hit, re.I):
        # the stand-in is stepping aside because a permanent hire arrived: the GOOD end of a story
        return dict(role=role, severity=1, tags=["interim stepping aside for a permanent hire (good news)"], quote=short(hit))
    low = sec.lower()
    pts, tags = base, []
    if re.search(r"effective immediately|with immediate effect|effective as of the date (hereof|of this)", low):
        pts += 2
        tags.append("effective immediately")
    if re.search(r"for cause", low) and not re.search(r"without cause|other than for cause", low):
        pts += 3
        tags.append("fired for cause")
    elif re.search(r"terminat\w* (the )?(employment|services)|was terminated|been terminated|without cause", low):
        pts += 2
        tags.append("let go (terminated)")
    no_disagree = re.search(NO_DISAGREE, low)
    if not no_disagree:
        pts += 1
        tags.append('no "not due to a disagreement" line')
    if re.search(r"disagreement", low) and not no_disagree:
        pts += 2
        tags.append("mentions a disagreement")
    interim = re.search(r"\b(interim|acting)\b[^.]{0,60}(chief financial|chief accounting|principal financial|principal accounting|cfo|controller|general counsel)", low)
    permanent = re.search(r"(appoint|name|promot|hire)\w*[^.]{0,120}(as|to serve as|to the (role|position) of)\s+(the\s+)?(company'?s\s+)?(executive vice president[^.]{0,40})?(chief financial officer|chief accounting officer|cfo)", low)
    search = re.search(r"(search (for|to identify)|has (begun|commenced|initiated|engaged)[^.]{0,40}search|executive search firm)", low)
    if interim:
        pts += 1
        tags.append("only an interim replacement")
    elif permanent:
        pts -= 1
        tags.append("permanent successor named")
    elif search:
        pts += 1
        tags.append("no successor yet (search under way)")
    else:
        pts += 1
        tags.append("no successor named")
    if re.search(r"retire", low) and "effective immediately" not in tags:
        pts -= 1
        tags.append("retirement")
    if re.search(r"(remain|continue)[^.]{0,80}(advis|consult|transition|until)", low) or \
            re.search(r"(consulting|transition|advisory) (agreement|services|period|role)", low):
        pts -= 1
        tags.append("stays on to help the handover")
    if re.search(r"pursue other (opportunities|interests)|personal reasons|family", low):
        tags.append('"other opportunities / personal reasons"')
    m = re.search(r"(since|in|joined[^.]{0,40}in) (january|february|march|april|may|june|july|august|september|october|november|december)?\s*(20[12]\d)", low)
    if m and role in ("CFO", "Chief accounting officer"):
        yrs = TODAY.year - int(m.group(3))
        if 0 <= yrs < 2:
            pts += 1
            tags.append(f"in the job under 2 years (since {m.group(3)})")
    return dict(role=role, severity=max(1, pts), tags=tags, quote=short(hit))


def grade_director_disagreement(text):
    sec = item_section(text, "5.02")
    for s in sentences(sec):
        if re.search(r"director", s, re.I) and re.search(r"(resign|declin|not stand)", s, re.I) \
                and re.search(r"disagree", s, re.I) \
                and not re.search(NO_DISAGREE.replace("disagreement", "disagree"), s, re.I):
            tags = ["director gave a disagreement as the reason"]
            pts = 6
            if re.search(r"(letter|correspondence)[^.]{0,80}(exhibit|attached|filed)", sec, re.I):
                tags.append("their letter is attached as an exhibit: read it")
                pts += 1
            return dict(role="Director", severity=pts, tags=tags, quote=short(s))
    return None


def firms_in(s):
    return [f.strip(" ,") for f in re.findall(r"([A-Z][A-Za-z&.,'’\- ]{1,60}?\b(?:LLP|LLC|P\.?C\.?|CPAs?|Ltd\.?))", s)]


def is_big4(name, big4):
    return any(b.lower() in (name or "").lower() for b in big4)


def grade_auditor_change(text, big4=(), next_tier=()):
    sec = item_section(text, "4.01")
    low = sec.lower()
    sents = sentences(sec)
    old, new, hit = "", "", ""
    for s in sents:
        fs = firms_in(s)
        if not fs:
            continue
        if not old and re.search(r"(dismiss|resign|declin\w* to stand|not to (re)?appoint|not be (re)?engaged|informed[^.]{0,60}(will not|would not))", s, re.I):
            old, hit = fs[0], s
        elif not new and re.search(r"(engag|appoint|approv\w* the (selection|engagement)|selected)", s, re.I):
            new = fs[-1]
    if not (old or re.search(r"certifying accountant", low)):
        return None
    pts, tags = 2, []
    quit_ = re.search(r"(resigned|declin\w* to stand|will not stand|informed the (company|audit committee)[^.]{0,80}(resign|declin|will not))", low)
    if quit_:
        pts += 3
        tags.append("the auditor quit (not fired)")
    else:
        tags.append("company dismissed the auditor")
    if old and is_big4(old, big4) and new and not is_big4(new, big4):
        pts += 2
        tier = "mid-tier" if any(n.lower() in new.lower() for n in next_tier) else "small"
        tags.append(f"Big 4 replaced by a {tier} firm")
    elif old and not is_big4(old, big4) and new and is_big4(new, big4):
        pts -= 1
        tags.append("upgraded to a Big 4 auditor")
    disagree = re.search(r"disagreement", low)
    no_disagree = re.search(NO_DISAGREE, low)
    if disagree and not no_disagree:
        pts += 3
        tags.append("disagreement with the auditor disclosed")
    none_rep = re.search(r"\bno\b[^.]{0,80}reportable events?|reportable events?[^.]{0,20}\bnone\b", low)
    except_rep = re.search(r"except (for )?[^.]{0,120}(were|was|have been|had) no (such |other )?(\"?)reportable", low)
    if re.search(r"material weakness", low) and (not none_rep or except_rep):
        pts += 2
        tags.append("material weakness listed as a reportable event")
    elif re.search(r"reportable event", low) and (not none_rep or except_rep):
        pts += 2
        tags.append("reportable event disclosed")
    if re.search(r"going concern", low):
        pts += 1
        tags.append("auditor's report had going-concern doubt")
    return dict(role=f"Auditor: {short(old, 60) or '?'} -> {short(new, 60) or '?'}", severity=max(1, pts),
                tags=tags, quote=short(hit or (sents[0] if sents else "")))


def grade_non_reliance(text):
    sec = item_section(text, "4.02")
    low = sec.lower()
    pts, tags = 7, []
    if re.search(r"4\.02\s*\(b\)|(independent (registered public )?accounting firm|auditor)[^.]{0,80}(advised|notified|informed) (the company|us|management)", low):
        pts += 2
        tags.append("the AUDITOR told the company (4.02(b))")
    areas = [a for a, rx in (("revenue", r"revenue"), ("inventory", r"inventor"), ("leases", r"lease"),
                             ("taxes", r"income tax"), ("warrants/derivatives", r"warrant|derivative"),
                             ("cash flow classification", r"statements? of cash flows"),
                             ("impairment", r"impairment"), ("acquisition accounting", r"business combination|purchase price"))
             if re.search(rx, low)]
    if areas:
        tags.append("areas: " + ", ".join(areas[:4]))
        if "revenue" in areas:
            pts += 1
    periods = re.findall(r"(?:fiscal |quarters? ended |years? ended )[A-Za-z]* ?\d{0,2},? ?(20\d\d)", sec)
    if periods:
        tags.append("periods: " + ", ".join(sorted(set(periods))))
    hit = next((s for s in sentences(sec) if re.search(r"(no longer be relied|not be relied|non-reliance)", s, re.I)), "")
    return dict(role="Financial statements", severity=pts, tags=tags, quote=short(hit))


NT_REASONS = [   # (label, regex, points) first match wins, most serious first
    ("restatement or investigation", r"restat|non-reliance|(audit committee|special committee|internal|independent)[^.]{0,40}investigation|internal review|special committee[^.]{0,40}review|whistleblower|subpoena|sec (inquiry|investigation)", 5),
    ("auditor problem (new, resigned, or not done)", r"(auditor|accounting firm|accountant)[^.]{0,80}(resign|dismiss|recently engaged|newly engaged|was engaged|has not (yet )?completed|unable to complete|needs additional time)|change in (the company'?s )?(independent )?(auditor|accountant)", 3),
    ("money trouble (going concern, lenders, financing)", r"going concern|forbearance|covenant|liquidity|refinanc|default|chapter 11|restructuring support", 3),
    ("weak controls / missing staff", r"material weakness|internal control|turnover|departure of (our|the) (chief financial|cfo|controller)|loss of (key )?(accounting|finance) (staff|personnel)|limited (accounting|finance) (staff|personnel)", 2),
    ("impairment or valuation", r"impairment|goodwill|valuation (of|allowance)|fair value", 1),
    ("an acquisition, new system or reorganization", r"acquisition|merger|erp|system (implementation|conversion)|reorganiz|spin-?off|divest", 0),
]


def grade_late_filing(text, form):
    t = clean(text)
    m = re.search(r"PART\s*III[^\n]{0,40}NARRATIVE", t, re.I)
    body = t[m.end():] if m else t
    m4 = re.search(r"PART\s*IV", body, re.I)
    narrative, part4 = (body[: m4.start()], body[m4.start():]) if m4 else (body, "")
    narrative = re.sub(r"State below in reasonable detail[^.]*\.", "", narrative, flags=re.I)
    low = narrative.lower()
    pts = 3 if "10-K" in (form or "").upper() else 2
    reason, add = "routine (needs more time, no specific problem)", 0
    for lab, rx, p in NT_REASONS:
        if re.search(rx, low):
            reason, add = lab, p
            break
    tags = [f"reason: {reason}"]
    pts += add
    # Part IV (3): "Is it anticipated that any significant change in results ... ?" Yes / No
    q3 = re.search(r"significant change in results[\s\S]{0,400}", part4, re.I)
    if q3:
        win = q3.group(0)
        yes = re.search(r"(☒|☑|■|\[\s*x\s*\]|\(\s*x\s*\)|x)\s*yes|yes\s*(☒|☑|■|\[\s*x\s*\]|\(\s*x\s*\))", win, re.I)
        no = re.search(r"(☒|☑|■|\[\s*x\s*\]|\(\s*x\s*\)|x)\s*no\b|no\s*(☒|☑|■|\[\s*x\s*\]|\(\s*x\s*\))", win, re.I)
        if yes and not no:
            pts += 1
            tags.append("warns results will change significantly vs last year")
    sents = [s for s in sentences(narrative) if not re.search(r"(Rule 12b-25|State below|reasonable detail|Part III|Part IV)", s, re.I)]
    hit = next((s for s in sents if re.search(r"(unable|could not|cannot|additional time|requires additional|not able|delay)", s, re.I)), sents[0] if sents else "")
    return dict(role="10-K" if "10-K" in (form or "").upper() else "10-Q", severity=pts, tags=tags, quote=short(hit), reason=reason)


FY_RX = (r"(chang\w+ (in |to )?(its |the |our )?(company'?s )?fiscal year[^.]{0,80}(from|to|end)"
         r"|fiscal year[^.]{0,30}(end|ending)[^.]{0,40}\bfrom\b[^.]{0,60}\bto\b"
         r"|transition (period|report)[^.]{0,120}fiscal year|fiscal year[^.]{0,120}transition (period|report))")


def grade_fiscal_year(text):
    """Only a real fiscal-year move counts. The Item 5.03 TITLE ("...; Change in Fiscal Year") is on
    every bylaw amendment, so a heading or a bylaw-only filing never counts."""
    sec = item_section(text, "5.03")
    hit = next((s for s in sentences(sec) if len(s) >= 60 and re.search(FY_RX, s, re.I)
                and not re.search(r"Amendments? to Articles", s, re.I)), "")
    if not hit:
        return None
    tags = ["fiscal year end moved"]
    if re.search(r"transition (period|report)", sec, re.I):
        tags.append("a short transition-period report is coming")
    return dict(role="Fiscal year", severity=2, tags=tags, quote=short(hit))


def grade_segment_change(text):
    sents = sentences(text)
    seg_rx = (r"(recast|realign\w*|reorganiz\w*|changed|change in|new|revised)[^.]{0,60}(reportable|operating) segments?"
              r"|(reportable|operating) segments?[^.]{0,60}(recast|realign\w*|reorganiz\w*|changed|have changed|were revised)")
    hit = next((s for s in sents if len(s) <= 450 and re.search(seg_rx, s, re.I)
                and not re.search(r"(ASU|Accounting Standards Update|2023-07|improvements to reportable segment disclosures)", s, re.I)), "")
    if not hit:
        return None
    pts, tags = 1, ["segments redrawn: last year's numbers are no longer comparable"]
    if re.search(r"(goodwill|impairment)", " ".join(sents[:400]), re.I) and re.search(r"(reporting units?|reallocat)", text, re.I):
        pts += 1
        tags.append("goodwill moved between reporting units (watch for an impairment)")
    if re.search(r"new (chief executive|ceo)|(chief executive|ceo)[^.]{0,40}(appointed|joined)", text, re.I):
        pts += 1
        tags.append("follows a new CEO (kitchen-sink risk)")
    return dict(role="Segments", severity=pts, tags=tags, quote=short(hit))


# ---------------------------------------------------------------------------
# Chains: link a company's signs across time
# ---------------------------------------------------------------------------
FOLLOW_ON = {"late_filing", "auditor_change", "non_reliance", "director_disagreement"}


def build_chains(ev, chain_days=180, asof=None):
    """One row per company with signs in the last chain_days. Score = the worst event of each kind,
    summed, + 3 if a finance/legal exit was FOLLOWED by a late filing, auditor change, restatement or
    director dispute (the classic order), + 2 for 3+ different kinds."""
    if ev is None or ev.empty:
        return pd.DataFrame()
    asof = pd.Timestamp(asof or TODAY)
    e = ev.copy()
    e["filed"] = pd.to_datetime(e["filed"], errors="coerce", format="mixed")
    e = e[e["filed"] >= asof - pd.Timedelta(days=chain_days)]
    rows = []
    for cik, g in e.groupby("cik"):
        g = g.sort_values("filed")
        worst = g.groupby("kind")["severity"].max()
        score = float(worst.sum())
        story = []
        fe = g[g["kind"] == "finance_exit"]
        after = g[g["kind"].isin(FOLLOW_ON)]
        classic = len(fe) and len(after) and (after["filed"].max() >= fe["filed"].min())
        if classic:
            score += 3
            story.append("finance exit came FIRST, then " + ", ".join(sorted(set(
                after[after["filed"] >= fe["filed"].min()]["label"]))).lower())
        if g["kind"].nunique() >= 3:
            score += 2
        steps = " -> ".join(f"{d:%b %d} {lab}" for d, lab in zip(g["filed"], g["label"]))
        last = g.iloc[-1]
        rows.append(dict(cik=cik, ticker=last["ticker"], company=last["company"], public_float=last["public_float"],
                         chain_score=round(score, 1), kinds=int(g["kind"].nunique()), events=len(g),
                         first=g["filed"].min().date().isoformat(), last=g["filed"].max().date().isoformat(),
                         classic=bool(classic), steps=steps, story="; ".join(story), link=last["url"]))
    out = pd.DataFrame(rows)
    return out.sort_values(["kinds", "chain_score"], ascending=False).reset_index(drop=True) if len(out) else out


# ---------------------------------------------------------------------------
# SEC access
# ---------------------------------------------------------------------------
def fts(query, forms, start, end, max_hits=400):
    params = {"forms": forms, "dateRange": "custom", "startdt": str(start), "enddt": str(end)}
    if query:
        params["q"] = query
    rows, frm = [], 0
    while frm < max_hits:
        params["from"] = frm
        data = common.get_json(EFTS, params=params, tries=4)
        hits = data.get("hits", {}).get("hits", [])
        total = data.get("hits", {}).get("total", {}).get("value", 0)
        if not hits:
            break
        for h in hits:
            s = h["_source"]
            adsh, fname = h["_id"].split(":", 1)
            ciks = s.get("ciks") or []
            if not ciks:
                continue
            cik = int(ciks[0])
            base = f"https://www.sec.gov/Archives/edgar/data/{cik}/{adsh.replace('-', '')}"
            rows.append(dict(accession=adsh, cik=cik, form=s.get("form") or s.get("file_type") or "",
                             filed=s.get("file_date"), items=",".join(s.get("items") or []),
                             doc_type=(s.get("file_type") or "").upper(), doc_url=f"{base}/{fname}",
                             url=f"{base}/{adsh}-index.htm"))
        frm += len(hits)
        if frm >= total:
            break
        time.sleep(0.25)
    return pd.DataFrame(rows)


def search_kind(kind, k, start, end, universe):
    qs = k.get("query")
    qs = qs if isinstance(qs, list) else [qs]
    frames = []
    for q in qs:
        frames.append(fts(q, k["forms"], start, end, k.get("max_hits", 400)))
        time.sleep(0.3)
    df = pd.concat([f for f in frames if len(f)], ignore_index=True) if any(len(f) for f in frames) else pd.DataFrame()
    if df.empty:
        return df
    if k.get("items"):
        want = set(k["items"])
        df = df[df["items"].apply(lambda s: bool(want & set(str(s).split(","))))]
    df = df[~df["form"].astype(str).str.endswith("/A")]
    df = df[~df["doc_type"].str.match(r"EX-(10|4|3|2|1)\b")]
    df = df[df["cik"].isin(universe)]
    # prefer the main document of each filing over its exhibits
    df["main"] = df["doc_type"].str.match(r"^(8-K|10-Q|10-K|NT)")
    df = df.sort_values(["main", "filed"], ascending=False).drop_duplicates("accession")
    return df


def read_text(url):
    from altdata.langdiff import fetch_text
    return fetch_text(url)


def grade(kind, text, row, cfg):
    if kind == "finance_exit":
        return grade_finance_exit(text)
    if kind == "director_disagreement":
        return grade_director_disagreement(text)
    if kind == "auditor_change":
        return grade_auditor_change(text, cfg.get("big4", []), cfg.get("next_tier", []))
    if kind == "non_reliance":
        return grade_non_reliance(text)
    if kind == "late_filing":
        return grade_late_filing(text, row["form"])
    if kind == "fiscal_year_change":
        return grade_fiscal_year(text)
    if kind == "segment_change":
        return grade_segment_change(text)
    return None


# ---------------------------------------------------------------------------
# Timing: did it happen after a quarter ended but before that quarter's report was filed?
# ---------------------------------------------------------------------------
_SUBS = {}


def submissions(cik):
    if cik not in _SUBS:
        try:
            _SUBS[cik] = common.get_json(f"https://data.sec.gov/submissions/CIK{int(cik):010d}.json", tries=2)
        except Exception:   # noqa: BLE001
            _SUBS[cik] = {}
        time.sleep(0.15)
    return _SUBS[cik]


def timing_tags(cik, filed, kind):
    """Extra points from the company's own filing calendar (data.sec.gov submissions)."""
    d = submissions(cik)
    rec = (d.get("filings") or {}).get("recent") or {}
    if not rec:
        return 0, []
    df = pd.DataFrame({k: rec.get(k, []) for k in ("form", "filingDate", "reportDate", "items")})
    if df.empty:
        return 0, []
    df["filingDate"] = pd.to_datetime(df["filingDate"], errors="coerce")
    df["reportDate"] = pd.to_datetime(df["reportDate"], errors="coerce")
    f = pd.Timestamp(filed)
    pts, tags = 0, []
    periodic = df[df["form"].isin(["10-Q", "10-K"]) & (df["filingDate"] < f)]
    fye = str(d.get("fiscalYearEnd") or "1231")
    if kind in ("finance_exit", "auditor_change") and len(periodic):
        last_rep = periodic["reportDate"].max()
        # the quarter that most recently ENDED before the event, from the fiscal year end month
        try:
            m0 = int(fye[:2])
        except ValueError:
            m0 = 12
        q_ends = []
        for y in (f.year - 1, f.year):
            for k in range(4):
                mm = (m0 + 3 * k - 1) % 12 + 1
                q_ends.append(pd.Timestamp(year=y, month=mm, day=1) + pd.offsets.MonthEnd(0))
        ended = max(q for q in q_ends if q < f)
        gap = (f - ended).days
        if pd.notna(last_rep) and last_rep < ended - pd.Timedelta(days=5) and gap <= 100:
            is_fy = ended.month == m0
            pts += 2
            tags.append(f"happened {gap} days after the {'fiscal year' if is_fy else 'quarter'} ended "
                        f"{ended:%b %d}, BEFORE that {'10-K' if is_fy else '10-Q'} was filed")
    if kind == "late_filing":
        prior = df[df["form"].isin(["NT 10-K", "NT 10-Q"]) & (df["filingDate"] < f - pd.Timedelta(days=5))
                   & (df["filingDate"] >= f - pd.Timedelta(days=730))]
        if len(prior):
            pts += 2
            tags.append(f"repeat late filer ({len(prior)} other late notice(s) in 2 years)")
    if kind == "finance_exit":
        prior = df[(df["form"] == "8-K") & df["items"].astype(str).str.contains("4.01")
                   & (df["filingDate"] >= f - pd.Timedelta(days=365)) & (df["filingDate"] < f)]
        if len(prior):
            pts += 1
            tags.append("auditor also changed in the last 12 months")
    return pts, tags


# ---------------------------------------------------------------------------
# Main run
# ---------------------------------------------------------------------------
def your_names():
    out = {}
    try:
        with open(os.path.join(ROOT, "watchlist.yaml")) as f:
            for c in (yaml.safe_load(f) or {}).get("companies") or []:
                if c.get("ticker"):
                    out[str(c["ticker"]).upper()] = "watchlist"
    except Exception:   # noqa: BLE001
        pass
    p = os.path.join(ROOT, "data", "fund", "live_rebalances.csv")
    if os.path.exists(p):
        try:
            reb = pd.read_csv(p)
            last = reb[reb["date"] == reb["date"].max()]
            for r in last.itertuples():
                if str(r.ticker) != "CASH":
                    out.setdefault(str(r.ticker).upper(), f"paper fund {r.side}")
        except Exception:   # noqa: BLE001
            pass
    return out


def collect(cfg, days):
    import redflags   # reuse its company list + public float loader
    st = cfg["settings"]
    companies = redflags.load_companies()
    log("SEC company list", len(companies) > 1000, f"{len(companies):,} listed companies")
    floats = pd.Series(dtype=float)
    try:
        floats = redflags.load_public_float()
        log("public float (XBRL frames)", len(floats) > 1000, f"{len(floats):,} companies")
    except Exception as e:   # noqa: BLE001
        log("public float (XBRL frames)", False, e)
    universe = set(companies.index)
    if st.get("min_public_float") and len(floats):
        universe &= set(floats[floats >= st["min_public_float"]].index)
    start, end = TODAY - dt.timedelta(days=days), TODAY
    rows = []
    for kind, k in cfg["kinds"].items():
        try:
            hits = search_kind(kind, k, start, end, universe)
        except Exception as e:   # noqa: BLE001
            log(f"search: {kind}", False, f"{type(e).__name__}: {e}")
            traceback.print_exc()
            continue
        kept, unread = 0, 0
        for i, r in enumerate(hits.itertuples()):
            if i >= st.get("max_reads_per_kind", 120):
                unread += 1
                continue
            try:
                g = grade(kind, read_text(r.doc_url), r._asdict(), cfg)
            except Exception as e:   # noqa: BLE001
                print(f"  could not read {r.doc_url}: {e}")
                continue
            if not g:
                continue
            extra, ttags = timing_tags(r.cik, r.filed, kind)
            c = companies.loc[r.cik] if r.cik in companies.index else None
            rows.append(dict(filed=str(r.filed)[:10], cik=r.cik, ticker=c["ticker"] if c is not None else "",
                             company=c["name"] if c is not None else "", public_float=floats.get(r.cik),
                             kind=kind, label=k["label"], severity=g["severity"] + extra,
                             role=g.get("role", ""), tags="; ".join(g["tags"] + ttags), quote=g.get("quote", ""),
                             form=r.form, accession=r.accession, url=r.url))
            kept += 1
        log(f"search: {kind}", True, f"{len(hits)} filings found, {kept} confirmed after reading"
            + (f", {unread} left unread (cap)" if unread else ""))
    ev = pd.DataFrame(rows, columns=EV_COLS)
    # one row per (company, kind, filing): drop the same 8-K found under two kinds' queries only if same kind
    return ev.drop_duplicates(["accession", "kind"])


def merge_history(new, cfg):
    p = os.path.join(OUT, "events.csv")
    old = pd.read_csv(p) if os.path.exists(p) else pd.DataFrame(columns=EV_COLS)
    allv = pd.concat([old, new], ignore_index=True)
    allv["is_new"] = ~allv["accession"].isin(set(old["accession"])) if len(old) else True
    allv = allv.drop_duplicates(["accession", "kind"], keep="last")   # newest grading wins
    keep_from = (pd.Timestamp(TODAY) - pd.Timedelta(days=cfg["settings"].get("history_days", 400))).date().isoformat()
    allv = allv[allv["filed"].astype(str) >= keep_from]
    allv[EV_COLS].sort_values(["filed", "severity"], ascending=False).to_csv(p, index=False)
    return allv


def money(x):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return "?"
    if x != x:
        return "?"
    return f"${x / 1e9:,.1f}B" if x >= 1e9 else f"${x / 1e6:,.0f}M"


def report(cfg, allv, chains, days):
    st = cfg["settings"]
    mine = your_names()
    start = (TODAY - dt.timedelta(days=days)).isoformat()
    week = allv[allv["filed"].astype(str) >= start].copy()
    week = week.sort_values("severity", ascending=False)
    L = [f"# Exit signs: {TODAY.isoformat()}", "",
         f"Filings from {start} to {TODAY.isoformat()} at listed US companies with at least "
         f"{money(st.get('min_public_float', 0))} public float. Each filing was READ and graded: "
         "**severity** = points for how worrying the wording and timing are (see EXITS.md). "
         "**Chain** = the same company's exit signs over the last "
         f"{st.get('chain_days', 180)} days linked together. **NEW** = first seen this run.", ""]
    n_by = week["kind"].value_counts()
    L.append("This run: " + ", ".join(f"{cfg['kinds'][k]['label'].lower()} {n_by.get(k, 0)}" for k in cfg["kinds"]) + ".")
    L.append("")

    hits_mine = week[week["ticker"].astype(str).str.upper().isin(mine)]
    if len(hits_mine):
        L += ["## On your names", ""]
        for r in hits_mine.itertuples():
            L.append(f"- **{r.ticker}** ({mine.get(str(r.ticker).upper())}): {r.label}, severity {r.severity}. {r.tags}. [filing]({r.url})")
        L.append("")

    L += ["## Exit chains (several signs at one company)", "",
          "Companies with 2+ different exit signs in the window. A finance chief leaving FIRST and then a late "
          "filing, auditor change or restatement is the classic sequence. Start here.", ""]
    ch = chains[chains["kinds"] >= 2] if len(chains) else chains
    if len(ch):
        L += ["| Company | Ticker | Public float | Chain score | Signs, in order | Why it ranks |", "|---|---|---|---|---|---|"]
        for r in ch.head(st.get("top_n", 25)).itertuples():
            L.append(f"| {r.company} | {r.ticker} | {money(r.public_float)} | {r.chain_score:g} | {r.steps} | "
                     f"{r.story or f'{r.kinds} different signs'} |")
    else:
        L.append("_No company has two different exit signs yet. Chains build up as weeks of history accumulate._")
    L.append("")

    def table(kind, title, intro):
        g = week[week["kind"] == kind]
        out = [f"## {title}", "", intro, ""]
        if g.empty:
            return out + ["_None this week._", ""]
        out += ["| Company | Ticker | Public float | Filed | Who / what | Severity | What the filing says | Grading notes |",
                "|---|---|---|---|---|---|---|---|"]
        for r in g.head(st.get("top_n", 25)).itertuples():
            new = " **NEW**" if getattr(r, "is_new", False) else ""
            out.append(f"| {r.company}{new} | {r.ticker} | {money(r.public_float)} | {r.filed} | {r.role} | {r.severity} | "
                       f"\"{short(r.quote, 220)}\" [filing]({r.url}) | {r.tags} |")
        return out + [""]

    L += table("finance_exit", "Finance and legal chiefs leaving",
               "CFO, chief accounting officer, controller, treasurer or general counsel (8-K Item 5.02). Highest severity first.")
    L += table("non_reliance", "Past numbers can't be trusted (restatements)", "8-K Item 4.02.")
    L += table("auditor_change", "Auditor changes", "8-K Item 4.01. Auditor quitting, Big 4 -> small firm, and disclosed disagreements score highest.")
    L += table("director_disagreement", "Directors quitting over a disagreement", "8-K Item 5.02(a).")
    L += table("late_filing", "Late filings, graded by the reason given", "NT 10-K / NT 10-Q.")
    L += table("fiscal_year_change", "Fiscal year changes", "8-K Item 5.03. Harmless alone; it breaks comparisons.")
    L += table("segment_change", "Segment changes", "Recast 8-Ks and 10-Q/10-K text. Harmless alone; matters inside a chain.")

    L += ["## Did these signs work in the past?", "",
          "The paper fund rebuilds each exit sign back to 2023 and checks what the stocks did next (vs small caps, "
          "3 months, short side: + = the stock lagged). See `data/fund/backtest/event_study.csv`.", ""]
    L += backtest_table()
    L += ["", "## Checks this run", ""] + [f"- {s['status']} {s['check']}: {s['note']}" for s in STATUS]
    return "\n".join(L) + "\n"


BT_LABELS = {
    "exit_cfo_immediate": "Finance chief left 'effective immediately'",
    "exit_cfo_interim": "Interim finance chief named",
    "exit_cfo_retire": "Finance chief retiring (control group)",
    "exit_auditor_big4_out": "Big 4 auditor out",
    "exit_auditor_quit": "Auditor quit",
    "exit_nonreliance": "Restatement (4.02)",
    "exit_late_10k": "Late 10-K",
    "exit_late_10q": "Late 10-Q",
    "exit_late_review": "Late filing citing restatement / investigation / weakness",
    "exit_fiscal_year": "Fiscal year change",
    "exit_segment_recast": "Segment recast",
    "exit_chain": "Exit chain (finance exit then late filing / auditor / restatement)",
}


def backtest_table():
    p = os.path.join(ROOT, "data", "fund", "backtest", "event_study.csv")
    if not os.path.exists(p):
        return ["_Backtest not run yet._"]
    s = pd.read_csv(p)
    s = s[s["signal"].isin(BT_LABELS)]
    if s.empty:
        return ["_The paper fund hasn't rebuilt the exit-sign history yet (next Monday's fund run does it)._"]
    out = ["| Sign | Cases | Edge, 3 months | Right how often | t-stat | Verdict |", "|---|---|---|---|---|---|"]
    for r in s.sort_values("t_63", ascending=False).itertuples():
        n, e, h, t = getattr(r, "n_63", 0), getattr(r, "edge_63", float("nan")), getattr(r, "hit_63", float("nan")), getattr(r, "t_63", float("nan"))
        verdict = "not enough cases" if (n or 0) < 30 else ("worked" if t >= 2 else ("backfired" if t <= -2 else "no clear edge"))
        out.append(f"| {BT_LABELS[r.signal]} | {int(n or 0):,} | {e:+.1%} | {h:.0%} | {t:.1f} | {verdict} |")
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--days", type=int, default=None)
    ap.add_argument("--max-reads", type=int, default=None, help="most filings to read per kind (first runs)")
    args = ap.parse_args()
    cfg = load_cfg()
    if args.max_reads:
        cfg["settings"]["max_reads_per_kind"] = args.max_reads
    days = args.days or cfg["settings"].get("days_back", 8)
    os.makedirs(os.path.join(OUT, "reports"), exist_ok=True)
    try:
        new = collect(cfg, days)
    except Exception as e:   # noqa: BLE001
        log("collect", False, f"{type(e).__name__}: {e}")
        traceback.print_exc()
        new = pd.DataFrame(columns=EV_COLS)
    allv = merge_history(new, cfg)
    chains = build_chains(allv, cfg["settings"].get("chain_days", 180))
    if len(chains):
        chains.to_csv(os.path.join(OUT, "chains_latest.csv"), index=False)
    md = report(cfg, allv, chains, days)
    for p in (os.path.join(OUT, "LATEST.md"), os.path.join(OUT, "reports", f"{TODAY.isoformat()}.md")):
        with open(p, "w") as f:
            f.write(md)
    lp = os.path.join(OUT, "run_log.csv")
    pd.concat([pd.read_csv(lp) if os.path.exists(lp) else pd.DataFrame(), pd.DataFrame(STATUS)]).to_csv(lp, index=False)
    try:   # add this report's "Why it matters" box (only this file: other trackers' files are theirs)
        import why
        p = os.path.join(OUT, "LATEST.md")
        with open(p) as f:
            md0 = f.read()
        box = why.explain("exits", md0, why.load_rules())
        if box:
            with open(p, "w") as f:
                f.write(why.insert(md0, box))
    except Exception as e:   # noqa: BLE001
        print("why box skipped:", e)
    print(md[:3000])


if __name__ == "__main__":
    main()
