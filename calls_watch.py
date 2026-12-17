"""
calls_watch.py: weekly "earnings call lie detector" report. Guide for humans: CALLS.md

Every Monday (and on demand) GitHub runs this for free. It:
  1. downloads the free transcript file (every US earnings call, refreshed daily),
  2. scores every call from the last 8 days market-wide, plus the latest call of every name you
     care about (watchlist, recent idea-screen hits, calls.yaml extras),
  3. compares each call with the same company's previous 8 calls (altdata/calls.py explains how),
  4. writes:
       data/calls/LATEST.md                 the weekly summary (line 1 has the date, for the digest)
       data/calls/companies/<TICKER>.md     full report per company: quotes, dropped talking points
       data/calls/scores.csv                every scored call ever (a time series you can chart)
       data/calls/reports/<date>.md         every past weekly summary
       data/calls/run_log.csv               what worked / failed each run

On your own computer:
    python calls_watch.py                  # full run (downloads 2.3 GB)
    python calls_watch.py --only PODD COCO # just these names, reads slices from the web (no big download)
"""
import argparse
import datetime as dt
import os
import sys
import time
import traceback

import pandas as pd
import yaml

from altdata import calls, common

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "data", "calls")
TODAY = dt.date.today()
RUN_DATE = TODAY.isoformat()
VERSION = 1          # bump when the word lists / scoring change, so old cached scores are redone
LOG = []


def log(step, status, note=""):
    LOG.append({"run_date": RUN_DATE, "step": step, "status": status, "note": str(note)[:300]})
    print(f"[{status}] {step} {note}", flush=True)


def load_yaml(name):
    p = os.path.join(ROOT, name)
    if not os.path.exists(p):
        return {}
    with open(p) as f:
        return yaml.safe_load(f) or {}


def my_names(cfg):
    """Watchlist (US) + recent idea-screen names + extras. Returns {ticker: why}."""
    out = {}
    for c in (load_yaml("watchlist.yaml").get("companies") or []):
        t = str(c.get("ticker", "")).upper()
        if t and "." not in t:
            out[t] = "watchlist"
    for t in (load_yaml("earnings.yaml").get("extra_tickers") or []):
        out.setdefault(str(t).upper(), "earnings list")
    for t in (cfg.get("extra_tickers") or []):
        out[str(t).upper()] = "calls.yaml"
    path = os.path.join(ROOT, "data", "screener", "history.csv")
    if os.path.exists(path):
        try:
            h = pd.read_csv(path)
            since = (TODAY - dt.timedelta(days=int(cfg.get("screener_days", 14)))).isoformat()
            for t, scr in h[h.run_date >= since][["ticker", "screen"]].itertuples(index=False):
                if isinstance(t, str) and "." not in t:
                    out.setdefault(t.upper(), f"idea screen: {scr}")
        except Exception as e:  # noqa: BLE001
            log("screener names", "FAILED", e)
    for t in (cfg.get("skip_tickers") or []):
        out.pop(str(t).upper(), None)
    return out


def company_names():
    try:
        data = common.get_json("https://www.sec.gov/files/company_tickers_exchange.json")
        df = pd.DataFrame(data["data"], columns=data["fields"])
        return {str(t).upper(): n for t, n in zip(df.ticker, df.name)}
    except Exception as e:  # noqa: BLE001
        log("company names", "FAILED", e)
        return {}


def market_caps(tickers):
    out = {}
    try:
        import yfinance as yf
    except ImportError:
        return out
    for t in tickers:
        try:
            out[t] = float(yf.Ticker(t.replace(".", "-")).fast_info["market_cap"]) / 1e6
        except Exception:  # noqa: BLE001
            pass
        time.sleep(0.2)
    return out


def moves_since(pairs):
    """{ticker: report_date} -> {ticker: (stock % since call, vs S&P 500 %)}."""
    out = {}
    if not pairs:
        return out
    try:
        import yfinance as yf
        start = (min(dt.date.fromisoformat(d) for d in pairs.values()) - dt.timedelta(days=7)).isoformat()
        tick = sorted(pairs) + ["SPY"]
        px = yf.download([t.replace(".", "-") for t in tick], start=start, progress=False, auto_adjust=True)["Close"]
        px.columns = [c.replace("-", ".") for c in px.columns]
        for t, d in pairs.items():
            if t not in px:
                continue
            s, spy = px[t].dropna(), px["SPY"].dropna()
            before = s[s.index < pd.Timestamp(d)]
            b_spy = spy[spy.index < pd.Timestamp(d)]
            if before.empty or s.empty:
                continue
            r = s.iloc[-1] / before.iloc[-1] - 1
            rs = spy.iloc[-1] / b_spy.iloc[-1] - 1 if not b_spy.empty else 0
            out[t] = (round(100 * r, 1), round(100 * (r - rs), 1))
    except Exception as e:  # noqa: BLE001
        log("price moves", "FAILED", e)
    return out


def conference_note(symbol, days=120):
    """What the same management said at investor conferences since (from conf_watch.py's history)."""
    path = os.path.join(ROOT, "data", "conferences", "history.csv")
    if not os.path.exists(path):
        return ""
    try:
        h = pd.read_csv(path)
        h = h[(h.ticker == symbol) & (pd.to_datetime(h.filed) >= pd.Timestamp(TODAY - dt.timedelta(days=days)))]
    except Exception:  # noqa: BLE001
        return ""
    if h.empty:
        return ""
    out = ["", "", "## At investor conferences since (vs this call)", "",
           "_From the conference tracker (data/conferences/companies/" + symbol + ".md has every quote)._", ""]
    for r in h.sort_values("filed", ascending=False).head(5).itertuples():
        q = f' "{r.quote}"' if isinstance(r.quote, str) and r.quote else ""
        out.append(f"- {r.filed}, {r.conference} ({r.kind}): **{r.verdict}**.{q}")
    return "\n".join(out) + "\n"


def usable(idx):
    return idx[idx.n_paras >= calls.MIN_PARAS]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--only", nargs="*", help="just these tickers (no market scan, no big download)")
    ap.add_argument("--file", help="use this local copy of the transcript parquet")
    args = ap.parse_args()
    cfg = load_yaml("calls.yaml")
    os.makedirs(os.path.join(OUT, "companies"), exist_ok=True)
    if not args.only:     # start clean so names you dropped don't leave old reports behind
        for f in os.listdir(os.path.join(OUT, "companies")):
            if f.endswith(".md"):
                os.remove(os.path.join(OUT, "companies", f))
    os.makedirs(os.path.join(OUT, "reports"), exist_ok=True)

    names = {t.upper(): "command line" for t in args.only} if args.only else my_names(cfg)
    market = bool(cfg.get("market_scan", True)) and not args.only
    log("universe", "OK", f"{len(names)} of your names: {', '.join(sorted(names))}")
    updated = calls.source_updated()

    # 1. Open the transcript source
    t0 = time.time()
    if args.file:
        path = args.file
    elif market:
        path = calls.download(os.path.join(os.environ.get("RUNNER_TEMP", "/tmp"), "calls.parquet"))
        log("download", "OK", f"{os.path.getsize(path) / 1e9:.2f} GB in {time.time() - t0:.0f}s")
    else:
        path = calls.SOURCE_URL
    src = calls.Source(path)
    idx = src.index(None if market else sorted(names))
    idx = usable(idx)
    log("index", "OK", f"{len(idx):,} usable calls, {idx.symbol.nunique():,} companies, latest {idx.report_date.max()}")

    # 2. Which calls to score
    since = (TODAY - dt.timedelta(days=int(cfg.get("lookback_days", 8)))).isoformat()
    recent = idx[(idx.report_date >= since) & (idx.report_date <= RUN_DATE)]
    targets = set(recent.symbol) | (set(names) & set(idx.symbol))
    missing = sorted(set(names) - set(idx.symbol))
    if missing:
        log("not in source", "NOTE", ", ".join(missing))
    nhist = int(cfg.get("history_calls", 8))
    want = (idx[idx.symbol.isin(targets)].sort_values("report_date")
            .groupby("symbol", group_keys=False).tail(nhist + 1))
    want_keys = [(r.symbol, int(r.fiscal_year), int(r.fiscal_quarter)) for r in want.itertuples()]

    cache_path = os.path.join(OUT, "scores.csv")
    cache = pd.read_csv(cache_path) if os.path.exists(cache_path) else pd.DataFrame()
    if len(cache):
        cache = cache[cache["version"] == VERSION] if "version" in cache else cache.iloc[0:0]
    have = set(zip(cache.symbol, cache.fiscal_year.astype(int), cache.fiscal_quarter.astype(int))) if len(cache) else set()
    recent_keys = {(r.symbol, int(r.fiscal_year), int(r.fiscal_quarter)) for r in recent.itertuples()}
    todo = [k for k in want_keys if k not in have or k in recent_keys]
    log("to score", "OK", f"{len(todo):,} calls ({len(recent_keys):,} from the last {cfg.get('lookback_days', 8)} days)")

    # 3. Score them (keeping the parsed Q&A of recent calls for the quotes section)
    meta = want.set_index(["symbol", "fiscal_year", "fiscal_quarter"]).report_date.to_dict()
    new_rows, recent_parsed, skipped = [], {}, 0
    t0 = time.time()
    for i in range(0, len(todo), 300):
        texts = src.transcripts(todo[i:i + 300])
        for k, paras in texts.items():
            try:
                m, p = calls.score_call(paras)
            except Exception as e:  # noqa: BLE001
                log(f"score {k}", "FAILED", e)
                continue
            if m is None:
                skipped += 1
                continue
            new_rows.append({"symbol": k[0], "fiscal_year": k[1], "fiscal_quarter": k[2],
                             "report_date": meta.get(k), "version": VERSION, "scored_on": RUN_DATE} | m)
            if k in recent_keys:
                recent_parsed[k] = p["exchanges"]
        print(f"  scored {min(i + 300, len(todo))}/{len(todo)} ({time.time() - t0:.0f}s)", flush=True)
    log("scoring", "OK", f"{len(new_rows):,} scored, {skipped:,} stubs/no Q&A skipped, {time.time() - t0:.0f}s")

    allm = pd.concat([cache, pd.DataFrame(new_rows)], ignore_index=True) if new_rows else cache
    allm = allm.drop_duplicates(["symbol", "fiscal_year", "fiscal_quarter"], keep="last")

    # 4. Shift scores, company by company
    metric_cols = [c for c in allm.columns if c not in ("shift_score", "drivers") and not c.startswith("z_")]
    scored = []
    for sym, g in allm[metric_cols].groupby("symbol"):
        scored.append(calls.shift_scores(g, min_prior=int(cfg.get("min_history_calls", 3)), window=nhist))
    allm = pd.concat(scored, ignore_index=True) if scored else allm
    # Shift score = percentile of the raw shift across every call scored (90 = bigger move toward
    # evasive than 90% of calls). Easier to read than a z-score average.
    allm["shift_score"] = allm["shift_raw"].rank(pct=True).mul(100).round(0)
    # How evasive vs. ALL companies (percentile of the 4 evasion measures, 0-100)
    ev = ["nonanswer_rate", "reask_rate", "hedge_answers", "low_relevance_rate"]
    allm["evasion_pct"] = allm[ev].rank(pct=True).mean(axis=1).mul(100).round(0)
    # Analyst mood: how positive the analysts' own questions were vs. all calls (0 = sourest).
    # The backtest found this is the one measure that predicted the next 1-3 months (BACKTEST.md).
    allm["analyst_mood"] = allm["analyst_tone"].rank(pct=True).mul(100).round(0)
    allm = allm.sort_values(["symbol", "report_date"])
    keep = [c for c in allm.columns if not c.startswith("z_")]
    allm[keep].to_csv(cache_path, index=False)
    log("save scores", "OK", f"{len(allm):,} calls in scores.csv")

    # 5. Market-wide ranking
    cnames = company_names()
    rec = allm.merge(recent[["symbol", "fiscal_year", "fiscal_quarter"]], on=["symbol", "fiscal_year", "fiscal_quarter"])
    rec = rec.dropna(subset=["shift_score"]).sort_values("shift_score", ascending=False)
    floor = float(cfg.get("min_market_cap_musd", 300))
    top_n = int(cfg.get("market_top", 15))
    allrec = allm.merge(recent[["symbol", "fiscal_year", "fiscal_quarter"]], on=["symbol", "fiscal_year", "fiscal_quarter"])
    sour_c = allrec.sort_values("analyst_mood").symbol.head(top_n * 3)
    caps = market_caps(list(dict.fromkeys(list(rec.symbol.head(top_n * 4)) + list(sour_c)))) if market else {}
    rec["mcap"] = rec.symbol.map(caps)
    flagged = rec[(rec.mcap >= floor)].head(top_n) if market else rec.head(0)
    allrec["mcap"] = allrec.symbol.map(caps)
    sour = allrec[allrec.mcap >= floor].sort_values("analyst_mood").head(int(cfg.get("sour_rows", 10))) if market else allrec.head(0)

    # 6. Company deep dives: watchlist/extras, top market flags, and screen names that scored high
    stale = (TODAY - dt.timedelta(days=int(cfg.get("stale_after_days", 150)))).isoformat()
    latest = allm.sort_values("report_date").groupby("symbol").tail(1).set_index("symbol")
    fresh = {s for s in latest.index if latest.at[s, "report_date"] >= stale}
    dd_min = float(cfg.get("deep_dive_min_score", 80))
    dd_syms = [s for s, why in names.items() if s in fresh and
               (not why.startswith("idea screen") or (latest.at[s, "shift_score"] or 0) >= dd_min)]
    dd_syms += [s for s in flagged.symbol.head(int(cfg.get("deep_dives_from_market", 5))) if s not in dd_syms]
    dd = {}
    for s in dd_syms:
        try:
            sidx = idx[idx.symbol == s].sort_values("report_date").tail(nhist + 1)
            texts = src.transcripts([(r.symbol, int(r.fiscal_year), int(r.fiscal_quarter)) for r in sidx.itertuples()])
            md, info = calls.deep_dive(s, sidx, texts, allm)
            if md:
                head = f"_{cnames.get(s, s)}. Why it's here: {names.get(s, 'top market-wide flag this week')}. Updated {RUN_DATE}._\n\n"
                lines = md.split("\n", 1)
                with open(os.path.join(OUT, "companies", f"{s}.md"), "w") as f:
                    f.write(lines[0] + "\n\n" + head + lines[1] + conference_note(s))
                dd[s] = info
        except Exception as e:  # noqa: BLE001
            log(f"deep dive {s}", "FAILED", f"{e} {traceback.format_exc()[-300:]}")
    log("deep dives", "OK", f"{len(dd)} company reports")

    shown = [s for s, w in names.items() if s in fresh]
    moves = moves_since({r.symbol: r.report_date for r in flagged.itertuples()} |
                        {r.symbol: r.report_date for r in sour.itertuples()} |
                        {s: str(latest.at[s, "report_date"]) for s in shown})

    # 7. Most evasive single answers of the week (market-wide, size floor applies)
    big = set(flagged.symbol) | set(names)
    capped = {s for s, c in caps.items() if c >= floor}
    exch = []
    for k, exs in recent_parsed.items():
        if market and k[0] not in capped and k[0] not in big:
            continue
        for e in exs:
            if e["evasion"] >= 4:
                exch.append((e["evasion"], k, e))
    exch.sort(key=lambda x: -x[0])
    seen, top_ex = set(), []
    for s, k, e in exch:
        if k[0] in seen:
            continue
        seen.add(k[0])
        top_ex.append((k, e))
        if len(top_ex) >= int(cfg.get("top_exchanges", 6)):
            break

    write_latest(names, flagged, sour, allm, fresh, dd, moves, top_ex, cnames, updated, market, len(recent_keys), cfg)
    pd.DataFrame(LOG).to_csv(os.path.join(OUT, "run_log.csv"), mode="a", index=False,
                             header=not os.path.exists(os.path.join(OUT, "run_log.csv")))


def fmt_move(m):
    if not m:
        return ""
    return f"{m[0]:+.1f}% ({m[1]:+.1f} vs S&P)"


def pctl(x):
    return "" if x is None or pd.isna(x) else f"{x:.0f}"


def write_latest(names, flagged, sour, allm, fresh, dd, moves, top_ex, cnames, updated, market, n_recent, cfg):
    L = [f"# Earnings call lie detector: {RUN_DATE}", "",
         "What executives said on their latest earnings calls, scored for hedging, dodged questions, analysts "
         "having to re-ask, and talking points that quietly disappeared, each compared with the **same company's "
         "previous 8 calls**. **Shift score** (0-100): how far the call moved toward evasive vs. the company's own "
         "history, ranked against every call scored (90 = a bigger shift than 90% of calls, 50 = typical). "
         "**Evasive vs all** (0-100): how evasive the call is in absolute terms vs. all companies. "
         "**Analyst mood** (0-100, 0 = sourest): how negative the analysts' questions were vs. all calls; in the "
         "backtest this was the one measure that predicted the stock over the next 1-3 months (`BACKTEST.md`). "
         "A flag means \"go read this call\", not \"they're lying\". How it works: `CALLS.md`.", ""]
    if market:
        L += [f"## Biggest shifts toward evasive this week (market-wide, {n_recent:,} calls in the last "
              f"{cfg.get('lookback_days', 8)} days, over ${cfg.get('min_market_cap_musd', 300):,.0f}M market cap)", ""]
        if flagged.empty:
            L += ["No company over the size floor moved far from its usual way of talking this week.", ""]
        else:
            L += ["| # | Company | Call date | Shift score | Evasive vs all | Analyst mood | What changed | Stock since call |",
                  "|---|---|---|---|---|---|---|---|"]
            for i, r in enumerate(flagged.itertuples(), 1):
                link = f"[{r.symbol}](companies/{r.symbol}.md)" if r.symbol in dd else r.symbol
                L.append(f"| {i} | {link} {cnames.get(r.symbol, '')[:28]} | {r.report_date} | **{pctl(r.shift_score)}** | "
                         f"{pctl(r.evasion_pct)} | {pctl(r.analyst_mood)} | {r.drivers or ''} | {fmt_move(moves.get(r.symbol))} |")
            L.append("")
        if not sour.empty:
            L += ["## Sourest analyst Q&As this week (the backtested signal)", "",
                  "Calls where the analysts' own questions were most negative. Over 2023-2026 the sourest fifth of calls "
                  "trailed the S&P 500 by about 4% over the next 3 months vs about 2% for the friendliest fifth "
                  "(`BACKTEST.md`). Partly the market under-reacting to bad news; worth a look for short ideas.", "",
                  "| Company | Call date | Analyst mood | Shift score | Stock since call |", "|---|---|---|---|---|"]
            for r in sour.itertuples():
                link = f"[{r.symbol}](companies/{r.symbol}.md)" if r.symbol in dd else r.symbol
                L.append(f"| {link} {cnames.get(r.symbol, '')[:28]} | {r.report_date} | **{pctl(r.analyst_mood)}** | "
                         f"{pctl(r.shift_score)} | {fmt_move(moves.get(r.symbol))} |")
            L.append("")

    def row(s, why):
        h = allm[allm.symbol == s]
        if h.empty:
            return None
        r = h.sort_values("report_date").iloc[-1]
        link = f"[{s}](companies/{s}.md)" if s in dd else s
        return (r.shift_score if not pd.isna(r.shift_score) else -1,
                f"| {link} | {why[:38]} | {r.report_date} | **{pctl(r.shift_score)}** | {pctl(r.evasion_pct)} | {pctl(r.analyst_mood)} | "
                f"{r.drivers or 'nothing unusual'} | {fmt_move(moves.get(s))} |")

    hdr = ["| Company | Why here | Latest call | Shift score | Evasive vs all | Analyst mood | What changed | Stock since call |",
           "|---|---|---|---|---|---|---|---|"]
    core = {s: w for s, w in names.items() if not w.startswith("idea screen")}
    screen = {s: w for s, w in names.items() if w.startswith("idea screen")}
    L += ["## Your watchlist", ""] + hdr
    for s in sorted(core):
        x = row(s, core[s]) if s in fresh else None
        L.append(x[1] if x else f"| {s} | {core[s]} | no recent call in the free source | | | | | |")
    L.append("")
    if screen:
        rows = sorted((x for s, w in screen.items() if s in fresh and (x := row(s, w))), key=lambda x: -x[0])
        n = int(cfg.get("screen_rows", 12))
        L += [f"## Idea-screen names: most evasive latest calls ({min(n, len(rows))} of {len(screen)} recent screen hits)", "",
              "Pairs a quantitative screen hit with what management sounded like. A beaten-down name with a high "
              "shift score is a short lead; one with a low score (straight answers) is a value lead.", ""] + hdr
        L += [x[1] for x in rows[:n]] + [""]

    if top_ex:
        L += ["## Most evasive answers of the week", "",
              "The single answers that scored worst on refusing, \"too early to say\", pushing to later, ignoring "
              "the question's words, or making the analyst re-ask.", ""]
        for k, e in top_ex:
            firm = f" ({e['firm']})" if e["firm"] else ""
            L += [f"### {k[0]} {cnames.get(k[0], '')}, FY{k[1]} Q{k[2]} call", "",
                  f"**{e['analyst']}{firm}:** {calls.clip(e['question'], 350)}", "",
                  f"**{' / '.join(e['answerers'])}:** {calls.clip(e['answer'], 450)}", "",
                  f"_Flagged because: {'; '.join(e['why'])}._", ""]

    hot = [(s, i) for s, i in dd.items() if i["talking_points"]["dropped"] or i["commitments"]]
    if hot:
        L += ["## Talking points that disappeared (your names + top flags)", ""]
        for s, i in hot[:8]:
            drops = ", ".join(f'"{g}"' for g, _ in i["talking_points"]["dropped"][:4])
            line = f"- **{s}:** stopped saying {drops}" if drops else f"- **{s}:**"
            if i["commitments"]:
                line += f". Numeric promise not repeated: \"{calls.clip(i['commitments'][0], 200)}\""
            L.append(line)
        L.append("")
    L += ["## Notes", "",
          f"- Source: free open transcript dataset (defeatbeta on Hugging Face), last refreshed {updated or 'unknown'}. "
          "Calls usually appear 1 to 3 days after they happen.",
          "- Research basis: Larcker & Zakolyukina (2012) deceptive-call word patterns; Gow, Larcker & "
          "Zakolyukina (2021) non-answers. Details and caveats in `CALLS.md`.",
          f"- Full numbers for every call: `data/calls/scores.csv`. Run log: `data/calls/run_log.csv`.", ""]
    text = "\n".join(L)
    with open(os.path.join(OUT, "LATEST.md"), "w") as f:
        f.write(text)
    with open(os.path.join(OUT, "reports", f"{RUN_DATE}.md"), "w") as f:
        f.write(text)
    log("write report", "OK", "data/calls/LATEST.md")


if __name__ == "__main__":
    try:
        main()
    except Exception as e:  # noqa: BLE001
        traceback.print_exc()
        log("run", "FAILED", e)
        os.makedirs(OUT, exist_ok=True)
        pd.DataFrame(LOG).to_csv(os.path.join(OUT, "run_log.csv"), mode="a", index=False,
                                 header=not os.path.exists(os.path.join(OUT, "run_log.csv")))
        sys.exit(1)
