"""
catalysts_watch.py: the weekly catalyst calendar for every company you follow.

WHAT IT DOES, in plain words
    For every ticker in watchlist.yaml (plus extra_tickers in catalysts.yaml) it collects the
    upcoming dates when the market will learn something: earnings, debt maturities, IPO
    lock-up expiries, FDA decisions, trial readouts, investor days, deal closings, annual
    meetings (details in altdata/catalysts.py). Then it compares with last week's run so you
    see which dates MOVED (a pushed-back readout or a later-than-usual earnings date is often
    the most useful signal of all), which are new and which quietly disappeared.

OUTPUT (all in data/catalysts/)
    LATEST.md        the calendar, read this (also goes in the Monday digest email)
    reports/         every past week's calendar
    catalysts.ics    calendar file: download it and import into Google Calendar / Apple
                     Calendar / Outlook to see every catalyst next to your classes
    calendar.csv     this week's events as a table (open in Excel)
    events.csv       every event ever seen, with first_seen / last_seen and the previous date
                     when it moved (the history)
    debt_walls.csv   principal due per fiscal year, per company
    run_log.csv      which sources worked or failed each run

Free: runs on GitHub Actions every Monday (.github/workflows/catalysts.yml), no Claude credits.
On your own computer:  python catalysts_watch.py
                       python catalysts_watch.py --only PODD,COCO
                       CATALYST_DEBUG=1 python catalysts_watch.py --only PODD   (prints every sentence it considered)
"""
import argparse
import datetime as dt
import hashlib
import os
import sys

import pandas as pd
import yaml

from altdata import catalysts as C

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "data", "catalysts")
RUN = dt.date.today()

TYPE_ORDER = ["Earnings", "FDA decision", "FDA advisory committee", "Clinical data", "Trial completion",
              "Regulatory submission", "Deal closing", "Investor day", "Investor conference", "Product launch", "Lock-up expiry",
              "Debt maturity", "Annual meeting", "Dividend", "Index rebalance", "Manual"]


# ---------------------------------------------------------------------------
# Settings
# ---------------------------------------------------------------------------
def load_settings():
    with open(os.path.join(ROOT, "watchlist.yaml")) as f:
        wl = yaml.safe_load(f) or {}
    path = os.path.join(ROOT, "catalysts.yaml")
    cs = {}
    if os.path.exists(path):
        with open(path) as f:
            cs = yaml.safe_load(f) or {}
    per = cs.get("tickers") or {}
    tickers, cfgs = [], {}
    for c in wl.get("companies") or []:
        t = str(c["ticker"])
        tickers.append(t)
        cfg = dict(per.get(t) or {})
        sponsor = (c.get("trials") or {}).get("sponsor") if isinstance(c.get("trials"), dict) else None
        if sponsor and "sponsor" not in cfg:
            cfg["sponsor"] = sponsor
        cfgs[t] = cfg
    for t in cs.get("extra_tickers") or []:
        t = str(t)
        if t not in tickers:
            tickers.append(t)
            cfgs[t] = dict(per.get(t) or {})
    for t, cfg in per.items():           # a ticker that only has manual events
        if t not in cfgs:
            tickers.append(t)
            cfgs[t] = dict(cfg or {})
    return tickers, cfgs, int(cs.get("near_days", 60)), int(cs.get("horizon_days", 730))


# ---------------------------------------------------------------------------
# History: what moved, what's new, what disappeared
# ---------------------------------------------------------------------------
def event_key(e):
    t = e["type"]
    if t == "Earnings":
        k = "next earnings"
    elif t in ("Lock-up expiry", "Annual meeting"):
        k = t
    elif t == "Trial completion":
        k = str(e.get("detail", "")).split(",")[0]          # the NCT id
    elif e.get("key_text"):
        k = e["key_text"]
    else:
        k = e["title"]
    return f"{e['ticker']}|{t}|{k}".lower()


def compare_history(cur, hist_path):
    """Returns (updated history DataFrame, moved, new, gone)."""
    cur = cur.copy()
    cur["key"] = [event_key(e) for e in cur.to_dict("records")]
    cur = cur.drop_duplicates("key")
    if os.path.exists(hist_path):
        hist = pd.read_csv(hist_path, dtype=str)
    else:
        hist = pd.DataFrame(columns=["key", "ticker", "type", "title", "date", "date_end", "precision",
                                     "first_seen", "last_seen", "previous_date", "moved_on"])
    first_run = hist.empty
    prev_run = hist["last_seen"].max() if not first_run else None
    prev = hist[hist["last_seen"] == prev_run].set_index("key") if prev_run else pd.DataFrame()
    moved, new = [], []
    rows = {r["key"]: r for r in hist.to_dict("records")}
    for e in cur.to_dict("records"):
        k, d = e["key"], str(e["date"])
        old = rows.get(k)
        if old is None:
            if not first_run:
                new.append(e)
            rows[k] = {"key": k, "ticker": e["ticker"], "type": e["type"], "title": e["title"], "date": d,
                       "date_end": str(e["date_end"]), "precision": e["precision"], "first_seen": RUN.isoformat(),
                       "last_seen": RUN.isoformat(), "previous_date": "", "moved_on": ""}
            continue
        if k in prev.index and str(prev.loc[k, "date"]) != d:
            moved.append(dict(e, previous_date=str(prev.loc[k, "date"]), previous_title=prev.loc[k, "title"]))
            old["previous_date"], old["moved_on"] = str(prev.loc[k, "date"]), RUN.isoformat()
        old.update({"title": e["title"], "date": d, "date_end": str(e["date_end"]), "precision": e["precision"],
                    "last_seen": RUN.isoformat()})
    gone = []
    if prev_run and prev_run != RUN.isoformat():
        cur_keys = set(cur["key"])
        for k, r in prev.iterrows():
            if k not in cur_keys and str(r["date_end"]) >= RUN.isoformat():
                gone.append(dict(r, key=k))
    return pd.DataFrame(list(rows.values())), moved, new, gone


# ---------------------------------------------------------------------------
# Writing it out
# ---------------------------------------------------------------------------
def when(e):
    d0, d1 = pd.Timestamp(e["date"]).date(), pd.Timestamp(e["date_end"]).date()
    if e["precision"] in ("exact", "estimated") and d0 == d1:
        s = f"{d0:%a %b %d, %Y}"
        return s + (" (est.)" if e["precision"] == "estimated" else "")
    if e["precision"] == "year":
        return f"{d0.year}"
    if d0.month == d1.month and d0.year == d1.year and d0.day == 1:
        return f"{d0:%b %Y}"
    return f"{d0:%b %d} - {d1:%b %d, %Y}"


SURE = {"exact": "exact", "estimated": "estimated", "window": "guided window", "year": "year only"}


def cell(s, n=220):
    s = str(s or "").replace("|", "/").replace("\n", " ").strip()
    return s if len(s) <= n else s[:n] + "..."


def link(e):
    src = cell(e.get("source"), 60)
    return f"[{src}]({e['url']})" if e.get("url") else src


def table(events, with_detail=True):
    if not events:
        return "_Nothing found._\n"
    head = "| When | Ticker | Event | How sure | " + ("Details | " if with_detail else "") + "Source |\n"
    head += "|---|---|---|---|" + ("---|" if with_detail else "") + "---|\n"
    lines = []
    for e in events:
        flag = " **(LATE)**" if e.get("flag") else ""
        lines.append(f"| {when(e)} | {e['ticker']} | {cell(e['title'], 120)}{flag} | {SURE.get(e['precision'], '')} | "
                     + (f"{cell(e.get('detail'))} | " if with_detail else "") + f"{link(e)} |")
    return head + "\n".join(lines) + "\n"


def ics(events):
    def esc(s):
        return str(s or "").replace("\\", "\\\\").replace(";", "\\;").replace(",", "\\,").replace("\n", "\\n")
    out = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//altdata-watchers//catalyst calendar//EN",
           "CALSCALE:GREGORIAN", "X-WR-CALNAME:Pitch catalysts"]
    stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    for e in events:
        if e["precision"] == "year":
            continue
        d0, d1 = pd.Timestamp(e["date"]).date(), pd.Timestamp(e["date_end"]).date()
        title = f"{e['ticker']}: {e['title']}"
        if d1 != d0:
            title = f"~{title} (window to {d1:%b %d})"
        desc = f"{SURE.get(e['precision'], '')}. {e.get('detail', '')}\nSource: {e.get('source', '')} {e.get('url', '')}"
        uid = hashlib.md5(event_key(e).encode()).hexdigest() + "@altdata-watchers"
        out += ["BEGIN:VEVENT", f"UID:{uid}", f"DTSTAMP:{stamp}", f"DTSTART;VALUE=DATE:{d0:%Y%m%d}",
                f"DTEND;VALUE=DATE:{d0 + dt.timedelta(days=1):%Y%m%d}", f"SUMMARY:{esc(title)}",
                f"DESCRIPTION:{esc(desc)}"]
        if e.get("url"):
            out.append(f"URL:{e['url']}")
        out.append("END:VEVENT")
    out.append("END:VCALENDAR")
    # iCalendar lines must be folded at 75 bytes
    folded = []
    for line in out:
        while len(line.encode()) > 74:
            cut = 74
            while len(line[:cut].encode()) > 74:
                cut -= 1
            folded.append(line[:cut])
            line = " " + line[cut:]
        folded.append(line)
    return "\r\n".join(folded) + "\r\n"


def build_report(events, walls, moved, new, gone, errors, tickers, near_days):
    soon_cut = RUN + dt.timedelta(days=near_days)
    dated = [e for e in events if e["precision"] != "year"]
    near = [e for e in dated if e["date"] <= soon_cut]
    later = [e for e in dated if e["date"] > soon_cut and e["type"] != "Debt maturity"]
    md = [f"# Catalyst calendar: {RUN.isoformat()}", "",
          f"Upcoming dates when the market learns something, for {', '.join(tickers)}. "
          "\"How sure\": exact = a date the company/exchange gave; estimated = calculated "
          "(e.g. lock-up = pricing + 180 days); guided window = management said a period like "
          "\"first half of 2027\". Import `catalysts.ics` into your calendar to see them all.", "",
          f"## Next {near_days} days", "", table(near)]

    md += ["## What changed since the last run", ""]
    if not (moved or new or gone):
        md.append("_No changes (or this is the first run, which sets the baseline)._\n")
    if moved:
        md += ["**Dates that moved** (a later date for a readout, approval, deal close or earnings report is "
               "often the story):", ""]
        for e in moved:
            d_old, d_new = pd.Timestamp(e["previous_date"]).date(), pd.Timestamp(e["date"]).date()
            arrow = "LATER" if d_new > d_old else "earlier"
            was = f"\"{cell(e.get('previous_title'), 100)}\" ({d_old:%b %d, %Y})"
            md.append(f"- **{e['ticker']}** {e['type']}: was {was}, now \"{cell(e['title'], 100)}\" ({when(e)}): "
                      f"{arrow} by {abs((d_new - d_old).days)} days. {link(e)}")
        md.append("")
    if new:
        md += ["**New this week:**", ""] + [f"- **{e['ticker']}** {when(e)}: {cell(e['title'], 150)} {link(e)}" for e in new] + [""]
    if gone:
        md += ["**No longer found** (the company may have dropped the language, or it moved into a form we "
               "don't read; check before concluding anything):", ""]
        md += [f"- **{g['ticker']}** {g['type']}: {cell(g['title'], 150)} (was {g['date']})" for g in gone] + [""]

    md += [f"## Later (after {near_days} days)", "", table(later, with_detail=False)]

    md += ["## Debt maturities", "",
           "Principal due by fiscal year (from the latest 10-K's XBRL data) and every named bond/loan in the "
           "latest 10-K and 10-Q. A big year coming up with weak cash flow = refinancing risk (or a restructuring case).", ""]
    any_debt = False
    for t in tickers:
        w = walls.get(t)
        notes = sorted([e for e in events if e["ticker"] == t and e["type"] == "Debt maturity"], key=lambda e: e["date"])
        if (w is None or w.empty) and not notes:
            continue
        any_debt = True
        md.append(f"### {t}")
        if w is not None and len(w):
            md.append(f"Due per fiscal year, $M (10-K as of {w['as_of'].iloc[0]}): " +
                      ", ".join(f"{r.fiscal_year}: {r.due_musd:,.0f}" for r in w.itertuples()))
        for e in notes:
            md.append(f"- {when(e)}: {cell(e['title'], 120)}" + (f" ({link(e)})" if e.get("url") else ""))
        md.append("")
    if not any_debt:
        md.append("_No debt maturities found._\n")

    guided = [e for e in events if e.get("key_text")]
    md += ["## In management's own words", "",
           "Every forward-looking sentence with a catalyst word and a future date, from the company's own 8-Ks, "
           "press releases, 10-Qs and 10-Ks of the last ~8 months. Quote these in a pitch (\"management guided "
           "topline data in 1H27\") and check whether consensus models it.", ""]
    if not guided:
        md.append("_None found._\n")
    for t in tickers:
        g = sorted([e for e in guided if e["ticker"] == t], key=lambda e: e["date"])
        if g:
            md.append(f"### {t}")
            for e in g:
                rep = f" (said in {e['mentions']} filings)" if e.get("mentions", 1) > 1 else ""
                md.append(f"- **{e['type']}, {when(e)}**{rep}: \"{cell(e['detail'], 400)}\" ({link(e)})")
            md.append("")

    md += ["## Not covered (no free source)", "",
           "- **Index adds/drops** (S&P, Russell) are announced only a week or two ahead; the quarterly S&P "
           "rebalance dates are listed, the names are not.",
           "- **Conference presentations** and **earnings call times** often appear only on the company's IR page.",
           "- **Court dates, contract renewals, channel-check dates**: add them by hand under `manual:` in "
           "`catalysts.yaml`.", ""]
    if errors:
        md += ["## Problems this run", "", "Sources that failed (the rest still ran):", ""] + [f"- {cell(x, 300)}" for x in errors] + [""]
    return "\n".join(md)


# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", help="comma-separated tickers")
    ap.add_argument("--out", default=OUT, help="output folder (default data/catalysts)")
    ap.add_argument("--dry-run", action="store_true", help="don't update the history file")
    a = ap.parse_args()

    tickers, cfgs, near_days, horizon = load_settings()
    if a.only:
        want = [x.strip().upper() for x in a.only.split(",")]
        tickers = [t for t in tickers if t.upper() in want] + [t for t in want if t not in [x.upper() for x in tickers]]
    os.makedirs(os.path.join(a.out, "reports"), exist_ok=True)

    events, walls, errors, log = [], {}, [], []
    for t in tickers:
        print(f"== {t}")
        ev, wall, errs = C.collect(t, cfgs.get(t, {}))
        print(f"   {len(ev)} events, {len(errs)} problems")
        events += ev
        walls[t] = wall
        errors += errs
        log.append({"run_date": RUN.isoformat(), "ticker": t, "events": len(ev), "errors": " / ".join(errs)})
    events += C.market_dates()

    # Keep upcoming events inside the horizon (debt maturities: any future year).
    cut = RUN + dt.timedelta(days=horizon)
    events = [e for e in events if e["date_end"] >= RUN and (e["date"] <= cut or e["type"] == "Debt maturity")]
    order = {t: i for i, t in enumerate(TYPE_ORDER)}
    events.sort(key=lambda e: (e["date"], order.get(e["type"], 99), e["ticker"]))

    cur = pd.DataFrame(events)
    hist_path = os.path.join(a.out, "events.csv")
    if len(cur):
        hist, moved, new, gone = compare_history(cur, hist_path)
    else:
        hist, moved, new, gone = None, [], [], []

    report = build_report(events, walls, moved, new, gone, errors, tickers, near_days)
    for path in (os.path.join(a.out, "LATEST.md"), os.path.join(a.out, "reports", f"{RUN.isoformat()}.md")):
        with open(path, "w") as f:
            f.write(report)
    with open(os.path.join(a.out, "catalysts.ics"), "w", newline="") as f:
        f.write(ics(events))
    if len(cur):
        cols = ["date", "date_end", "precision", "ticker", "type", "title", "detail", "source", "url"]
        cur[cols].to_csv(os.path.join(a.out, "calendar.csv"), index=False)
        if not a.dry_run:
            hist.sort_values(["ticker", "date"]).to_csv(hist_path, index=False)
    wall_rows = [w.assign(ticker=t) for t, w in walls.items() if w is not None and len(w)]
    if wall_rows:
        pd.concat(wall_rows).to_csv(os.path.join(a.out, "debt_walls.csv"), index=False)
    lp = os.path.join(a.out, "run_log.csv")
    pd.DataFrame(log).to_csv(lp, mode="a", header=not os.path.exists(lp), index=False)
    print(f"\nWrote {len(events)} events -> {a.out}/LATEST.md and catalysts.ics "
          f"({len(moved)} moved, {len(new)} new, {len(gone)} gone, {len(errors)} problems)")


if __name__ == "__main__":
    sys.exit(main())
