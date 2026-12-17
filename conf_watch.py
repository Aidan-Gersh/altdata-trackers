"""
conf_watch.py: CONFERENCE vs EARNINGS CALL tone tracker. Guide for humans: CONFERENCES.md

Twice a week GitHub runs this for free (no Claude credits). It:
  1. searches SEC EDGAR for every 8-K filed in the last few days that mentions an investor
     conference, fireside chat or investor day, keeping only Reg FD filings (Item 7.01) that are
     NOT earnings releases: mid-quarter updates, conference slide decks and transcripts,
  2. for each company worth $300M+, finds what management said last time on the record:
     the last earnings call (free transcript dataset, same one as the call lie detector) and
     the last earnings press release (SEC),
  3. compares the two with altdata/conftone.py: guidance raised / reaffirmed / low end,
     quarter-to-date comments, guidance numbers, tone gap, talking points dropped on stage,
  4. writes:
       data/conferences/LATEST.md               weekly summary (line 1 has the date)
       data/conferences/companies/<TICKER>.md    every conference document per company, quotes in full
       data/conferences/history.csv              every document ever scored (for charts/backtest)
       data/conferences/reports/<date>.md        past weekly summaries
       data/conferences/run_log.csv              what worked / failed

On your own computer:
    python conf_watch.py                      # normal run (last `lookback_days` days)
    python conf_watch.py --backfill 365       # fill the history for the "did it work?" table
    python conf_watch.py --only PODD COCO     # just these names
"""
import argparse
import datetime as dt
import os
import re
import time
import traceback

import pandas as pd
import yaml

from altdata import calls, common, conftone, edgar, langdiff
import calls_watch

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "data", "conferences")
TODAY = dt.date.today()
RUN_DATE = TODAY.isoformat()
VERSION = 1           # bump when conftone.py's word lists change, so old rows get redone
LOG = []
QUERY = '"conference" OR "fireside chat" OR "investor day" OR "analyst day"'


def log(step, status, note=""):
    LOG.append({"run_date": RUN_DATE, "step": step, "status": status, "note": str(note)[:300]})
    print(f"[{status}] {step} {note}", flush=True)


def load_yaml(name):
    p = os.path.join(ROOT, name)
    if not os.path.exists(p):
        return {}
    with open(p) as f:
        return yaml.safe_load(f) or {}


def ticker_of(display_name):
    """'Dollar Tree, Inc.  (DLTR)  (CIK 0000935703)' -> 'DLTR' (first listed ticker)."""
    m = re.search(r"\(([A-Z0-9.\-]{1,8})(?:,[^)]*)?\)\s*\(CIK", display_name or "")
    return m.group(1).replace("-", ".") if m else ""


def clean_name(display_name):
    return re.sub(r"\s*\(.*$", "", display_name or "").strip()


# ---------------------------------------------------------------------------
# 1. Find conference documents on EDGAR
# ---------------------------------------------------------------------------
def find_docs(start, end, chunk_days=2, max_hits=9000):
    """Every Item 7.01 (Reg FD), non-earnings 8-K exhibit mentioning a conference, start..end."""
    frames, d = [], start
    while d <= end:
        e = min(d + dt.timedelta(days=chunk_days - 1), end)
        try:
            h = edgar.full_text_search(QUERY, forms="8-K", start=d.isoformat(), end=e.isoformat(), max_hits=max_hits)
            frames.append(h)
            log(f"search {d}..{e}", "OK", f"{len(h)} hits")
        except Exception as ex:  # noqa: BLE001
            log(f"search {d}..{e}", "FAILED", ex)
        d = e + dt.timedelta(days=1)
    if not frames:
        return pd.DataFrame()
    df = pd.concat(frames, ignore_index=True)
    if df.empty:
        return df
    items = df["items"].fillna("")
    keep = (items.str.contains("7.01", regex=False) & ~items.str.contains("2.02", regex=False)
            & df["file_type"].fillna("").str.upper().str.startswith("EX-99"))
    df = df[keep].copy()
    df["ticker"] = df.company.map(ticker_of)
    df["name"] = df.company.map(clean_name)
    df = df[df.ticker != ""].drop_duplicates(["accession", "file"])
    return df.reset_index(drop=True)


# ---------------------------------------------------------------------------
# 2. The baseline: last earnings call + last earnings release before the conference
# ---------------------------------------------------------------------------
class Baselines:
    def __init__(self, tickers, local_parquet=None):
        self.release_cache, self.ft_cache = {}, {}
        self.src, self.idx = None, pd.DataFrame()
        try:
            path = local_parquet or calls.SOURCE_URL
            self.src = calls.Source(path)
            idx = self.src.index(sorted(tickers))
            self.idx = idx[idx.n_paras >= calls.MIN_PARAS]
            log("transcript index", "OK", f"{len(self.idx):,} calls for {self.idx.symbol.nunique()} of {len(tickers)} companies")
        except Exception as e:  # noqa: BLE001
            log("transcript index", "FAILED", e)

    def call(self, ticker, before, max_age=150):
        """(label, management text) of the last earnings call before `before`, or (None, None)."""
        if self.idx.empty:
            return None, None
        rows = self.idx[(self.idx.symbol == ticker) & (self.idx.report_date < before)]
        if rows.empty:
            return None, None
        r = rows.sort_values("report_date").iloc[-1]
        if (pd.Timestamp(before) - pd.Timestamp(r.report_date)).days > max_age:
            return None, None
        k = (r.symbol, int(r.fiscal_year), int(r.fiscal_quarter))
        try:
            paras = self.src.transcripts([k]).get(k)
            if not paras:
                return None, None
            return f"Q{k[2]} FY{k[1]} call ({str(r.report_date)[:10]})", conftone.call_mgmt_text(paras)
        except Exception as e:  # noqa: BLE001
            log(f"call text {ticker}", "FAILED", e)
            return None, None

    def release(self, ticker, before):
        """(label, html, text) of the last earnings press release (8-K Item 2.02) before `before`."""
        key = (ticker, before)
        if key in self.release_cache:
            return self.release_cache[key]
        out = (None, None, None)
        try:
            if ticker not in self.ft_cache:
                self.ft_cache[ticker] = langdiff.filings_table(ticker)
            ft = self.ft_cache[ticker]
            ft = ft[ft.filed < before]
            rel = langdiff.earnings_releases(ft, n=1)
            if len(rel):
                url = langdiff.exhibit_991_url(rel.iloc[0])
                time.sleep(0.2)
                html = common.get(url, timeout=60).text
                out = (f"earnings release ({rel.iloc[0].filed})", html, langdiff.html_to_text(html))
        except Exception as e:  # noqa: BLE001
            log(f"release {ticker}", "FAILED", e)
        self.release_cache[key] = out
        return out


# ---------------------------------------------------------------------------
# 3. Score one document
# ---------------------------------------------------------------------------
def score_doc(row, base):
    time.sleep(0.15)
    html = common.get(row.url, timeout=60).text
    text = langdiff.html_to_text(html)
    if not conftone.is_conference(text):
        return None, None
    filed = str(pd.Timestamp(row.filed).date())
    rel_label, rel_html, rel_text = base.release(row.ticker, filed)
    turns = conftone.split_turns(text)
    kind = conftone.doc_kind(text, turns)
    call_label, call_text = (base.call(row.ticker, filed) if kind == "transcript" else (None, None))
    if kind == "transcript" and call_text:
        b_text, b_label, b_kind = call_text, call_label, "call"
    else:
        b_text, b_label, b_kind = (conftone.strip_boilerplate(rel_text) if rel_text else None), rel_label, "release"
    r = conftone.analyze(text, html, b_text, rel_html, b_kind)
    # Logistics-only notices ("we will present at X conference, webcast here") carry no information
    if r["conf"]["words"] < 120 and not r["stance"]:
        return None, None
    lab, quote = conftone.best_quote(r["stance"])
    gm = "; ".join(f"{conftone.guidance.label(g['item'])} {g['change']} ({conftone.guidance.fmt(g['old'])} -> "
                   f"{conftone.guidance.fmt(g['item'])})" for g in r["guide_rows"] if g["change"] != "maintained")
    row_out = {
        "run_date": RUN_DATE, "version": VERSION, "ticker": row.ticker, "company": row.name, "cik": row.cik,
        "filed": filed, "accession": row.accession, "file": row.file, "url": row.url,
        "conference": r["conference"], "kind": r["kind"], "verdict": r["verdict"],
        "n_raised": r["counts"]["raised"], "n_lowered": r["counts"]["lowered"], "n_reaffirmed": r["counts"]["reaffirmed"],
        "n_softer": r["counts"]["softer"], "n_stronger": r["counts"]["stronger"], "n_qtd": r["counts"]["quarter-to-date"],
        "guide_changes": gm, "baseline": b_label or "", "baseline_kind": b_kind if b_text else "",
        "words": r["conf"]["words"], "tone_conf": r["conf"]["tone"], "tone_base": (r.get("base") or {}).get("tone"),
        "tone_gap": r.get("tone_gap"), "hedge_gap": r.get("hedge_gap"),
        "quote_label": lab, "quote": conftone.calls.clip(quote, 400) if quote else "",
    }
    return row_out, r


def company_md(row, r):
    """Markdown section for one conference document (goes into companies/<TICKER>.md)."""
    L = [f"## {row['filed']}: {row['conference'] or 'investor conference'} ({row['kind']})", "",
         f"[SEC filing]({row['url']}). Compared with: {row['baseline'] or 'nothing (no earlier call or release found)'}. "
         f"**Verdict: {row['verdict']}.**", ""]
    if row["tone_gap"] is not None and not pd.isna(row["tone_gap"]):
        L.append(f"- Net tone (confident minus negative words per 1,000): {row['tone_conf']} on stage vs "
                 f"{row['tone_base']} in the {row['baseline_kind']} (gap {row['tone_gap']:+}).")
    if row["guide_changes"]:
        L.append(f"- Guidance numbers vs the last earnings release: {row['guide_changes']}.")
    if r["stance"]:
        L += ["", "**What they said about guidance and recent trends (verbatim):**", ""]
        order = {"lowered": 0, "raised": 1, "quarter-to-date": 2, "softer": 3, "reaffirmed": 4, "stronger": 5}
        seen = set()
        for lab, s in sorted(r["stance"], key=lambda x: order.get(x[0], 9))[:10]:
            if s in seen:
                continue
            seen.add(s)
            L.append(f"- [{lab}] \"{calls.clip(s, 450)}\"")
    if r.get("dropped"):
        L += ["", "**Phrases management repeated on the earnings call but never said on stage:** " +
              ", ".join(f'"{g}" ({c}x on the call)' for g, c in r["dropped"])]
    if r.get("unrepeated"):
        L += ["", "**Numbers they promised on the call and did not repeat on stage** (could just be a short session):", ""]
        L += [f"- \"{calls.clip(s, 300)}\"" for s in r["unrepeated"]]
    if r.get("new_phrases"):
        L += ["", "**New phrases vs the earnings release:** " + ", ".join(f'"{g}"' for g, _ in r["new_phrases"])]
    return "\n".join(L) + "\n"


def write_company(row, r):
    path = os.path.join(OUT, "companies", f"{row['ticker']}.md")
    sec = company_md(row, r)
    old = open(path).read() if os.path.exists(path) else ""
    if row["accession"] in old and row["file"] in old:
        return
    head = (f"# {row['ticker']}: what management said at investor conferences vs the earnings call\n\n"
            f"_{row['company']}. Newest first. Guide: CONFERENCES.md_\n\n")
    body = old.split("\n\n", 2)[2] if old.startswith("# ") and old.count("\n\n") >= 2 else old
    with open(path, "w") as f:
        f.write(head + sec + "\n" + body)


# ---------------------------------------------------------------------------
# 4. Did it work? (forward returns by verdict, from history.csv)
# ---------------------------------------------------------------------------
def backtest(hist):
    old = hist[pd.to_datetime(hist.filed) <= pd.Timestamp(TODAY - dt.timedelta(days=35))].copy()
    if len(old) < 40:
        return None
    try:
        import calls_backtest
        wide = calls_backtest.load_prices(sorted(old.ticker.unique()), str(pd.to_datetime(old.filed).min().date()))
    except Exception as e:  # noqa: BLE001
        log("backtest prices", "FAILED", e)
        return None
    rows = []
    for r in old.itertuples():
        f = calls_backtest.fwd_returns(wide, r.ticker, r.filed, horizons=(5, 21))
        if f:
            rows.append({"verdict": r.verdict, "tone_gap": r.tone_gap} | f)
    if not rows:
        return None
    bt = pd.DataFrame(rows)
    for c in ("xret5", "xret21"):
        lo, hi = bt[c].quantile([0.01, 0.99])
        bt[c] = bt[c].clip(lo, hi)
    g = bt.groupby("verdict").agg(n=("xret21", "size"), x5=("xret5", "mean"), x21=("xret21", "mean"),
                                   hit=("xret21", lambda s: (s > 0).mean()))
    g = g.reindex([v for v in conftone.VERDICT_RANK if v in g.index])
    tg = bt.dropna(subset=["tone_gap"])
    q = None
    if len(tg) >= 50:
        tg["fifth"] = pd.qcut(tg.tone_gap.rank(method="first"), 5, labels=["most negative", "2", "3", "4", "most positive"])
        q = tg.groupby("fifth", observed=True).agg(n=("xret21", "size"), x21=("xret21", "mean"))
    return g, q, len(bt)


# ---------------------------------------------------------------------------
# 5. The weekly report
# ---------------------------------------------------------------------------
def pct(x):
    return "" if x is None or pd.isna(x) else f"{100 * x:+.1f}%"


def esc(s):
    return str(s or "").replace("|", "/").replace("\n", " ")


def write_latest(new, hist, names, moves, bt, window, n_found, blocked=0):
    L = [f"# Conference vs earnings call tone, run {RUN_DATE}", "",
         "_What management said on stage at investor conferences (mid-quarter, filed with the SEC under Reg FD) compared "
         "with its last earnings call or earnings release. Guide: CONFERENCES.md. Full quotes per company: "
         "data/conferences/companies/._", "",
         f"Window: {window}. {n_found} conference filings found on EDGAR; {len(new)} had something to say "
         "(the rest were schedule notices or small companies).", ""]
    if blocked:
        L += [f"**Warning: the SEC refused {blocked} of {n_found} downloads (HTTP 403).** The SEC blocks requests that "
              "don't carry a contact email. Fix: add the repo secret ALTDATA_CONTACT (Settings > Secrets and variables > "
              "Actions), then re-run. Until then this report is empty for that reason, not because nobody spoke.", ""]

    def table(df, title, n):
        if df.empty:
            return
        L.extend([f"## {title}", "",
                  "| Ticker | Company | Filed | Conference | Doc | Verdict | Tone vs last time | Guidance numbers | Stock since | Key quote |",
                  "|---|---|---|---|---|---|---|---|---|---|"])
        for r in df.head(n).itertuples():
            mv = moves.get(r.ticker)
            tg = "" if r.tone_gap is None or pd.isna(r.tone_gap) else f"{r.tone_gap:+.1f} vs {r.baseline_kind}"
            L.append(f"| {r.ticker} | {esc(r.company)[:32]} | {r.filed} | {esc(r.conference)[:55]} | [{r.kind}]({r.url}) | "
                     f"{r.verdict} | {tg} | {esc(r.guide_changes)[:90]} | "
                     f"{'' if not mv else f'{mv[0]:+.1f}% ({mv[1]:+.1f}% vs S&P)'} | "
                     f"{('[' + r.quote_label + '] ' + esc(r.quote)[:220]) if r.quote else ''} |")
        L.append("")

    mine = hist[hist.ticker.isin(names) & (pd.to_datetime(hist.filed) >= pd.Timestamp(TODAY - dt.timedelta(days=120)))]
    mine = mine.sort_values("filed", ascending=False)
    if len(mine):
        table(mine, "Your names (last 120 days)", 15)
    else:
        L += ["## Your names", "", "No conference filings from your names in the last 120 days. "
              "(Your names: " + ", ".join(sorted(names)) + ". Many companies only webcast and file nothing; "
              "see CONFERENCES.md for how to read those by hand.)", ""]

    if len(new):
        new = new.assign(rank=new.verdict.map(conftone.VERDICT_RANK)).sort_values(["rank", "tone_gap"])
        moved = new[new.verdict.isin(["below plan / low end", "above plan / high end"])]
        table(moved, "Guidance moved mid-quarter (biggest tells)", 20)
        soft = new[new.verdict.isin(["softer tone"])]
        tone = new.dropna(subset=["tone_gap"]).sort_values("tone_gap")
        tone = tone[(tone.tone_gap < 0) & ~tone.index.isin(moved.index)]
        table(pd.concat([soft, tone]).drop_duplicates("accession"), "Sounded worse than on the last call", 12)
        up = new[new.verdict == "upbeat tone"]
        table(up, "Sounded better than on the last call", 8)

        qtd = []
        for r in new.itertuples():
            if r.quote_label == "quarter-to-date" and r.quote:
                qtd.append(f"- **{r.ticker}** ({esc(r.conference)[:50]}, {r.filed}): \"{esc(r.quote)[:300]}\"")
        if qtd:
            L += ["## Quarter-to-date comments (the market-moving part, verbatim)", ""] + qtd[:15] + [""]

        L += ["## Signals this week", ""]
        for r in new.itertuples():
            if r.verdict == "below plan / low end":
                L.append(f"- Mid-quarter warning: {r.ticker} at {esc(r.conference)[:60]} ({r.filed})")
            elif r.verdict == "above plan / high end":
                L.append(f"- Mid-quarter raise: {r.ticker} at {esc(r.conference)[:60]} ({r.filed})")
            if r.tone_gap is not None and not pd.isna(r.tone_gap) and r.tone_gap <= -15:
                L.append(f"- Tone drop vs last time: {r.ticker} net tone {r.tone_gap:+.1f} per 1,000 words ({r.kind} vs {r.baseline_kind})")
            if r.kind == "transcript":
                L.append(f"- Full fireside chat transcript filed: {r.ticker} ({esc(r.conference)[:60]})")
        if names & set(new.ticker):
            for t in sorted(names & set(new.ticker)):
                v = new[new.ticker == t].iloc[0].verdict
                L.append(f"- Your name spoke at a conference: {t} ({v})")
        L.append("")

    L += ["## Did it work? (history in this repo)", ""]
    if bt is None:
        L.append(f"Not enough history yet ({len(hist)} documents scored; needs 40+ that are at least 5 weeks old). "
                 "Run the workflow once with backfill_days = 365 to fill it.")
    else:
        g, q, n = bt
        L += [f"Stock return vs the S&P 500 after the filing ({n} documents, first close after filing, extremes trimmed):", "",
              "| Verdict | Documents | Next 5 trading days | Next 21 trading days | Share beating S&P (21d) |", "|---|---|---|---|---|"]
        for v, r in g.iterrows():
            L.append(f"| {v} | {int(r.n)} | {pct(r.x5)} | {pct(r.x21)} | {r.hit:.0%} |")
        if q is not None:
            L += ["", "| Tone vs last time (fifths) | Documents | Next 21 trading days |", "|---|---|---|"]
            for k, r in q.iterrows():
                L.append(f"| {k} | {int(r.n)} | {pct(r.x21)} |")
        L += ["", "_Small samples are noisy: under ~30 documents a row, treat the number as a hint, not proof._"]
    L.append("")
    md = "\n".join(L)
    with open(os.path.join(OUT, "LATEST.md"), "w") as f:
        f.write(md)
    with open(os.path.join(OUT, "reports", f"{RUN_DATE}.md"), "w") as f:
        f.write(md)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--backfill", type=int, default=0, help="also score this many past days (fills history.csv)")
    ap.add_argument("--only", nargs="*", help="just these tickers")
    ap.add_argument("--file", help="local copy of the transcript parquet")
    args = ap.parse_args()
    cfg = load_yaml("conferences.yaml")
    for d in ("companies", "reports"):
        os.makedirs(os.path.join(OUT, d), exist_ok=True)
    names = set(calls_watch.my_names(load_yaml("calls.yaml")))
    names |= {str(t).upper() for t in (cfg.get("extra_tickers") or [])}

    hist_path = os.path.join(OUT, "history.csv")
    hist = pd.read_csv(hist_path) if os.path.exists(hist_path) else pd.DataFrame()
    if len(hist) and "version" in hist:
        hist = hist[hist.version == VERSION]
    done = set(zip(hist.accession, hist.file)) if len(hist) else set()

    days = max(args.backfill, int(cfg.get("lookback_days", 8)))
    if not len(hist) and not args.backfill:
        days = max(days, int(cfg.get("first_run_days", 45)))
    start = TODAY - dt.timedelta(days=days)
    window = f"{start} to {RUN_DATE}"
    docs = find_docs(start, TODAY, chunk_days=int(cfg.get("search_chunk_days", 2)))
    log("conference filings", "OK", f"{len(docs)} Item 7.01 exhibits from {docs.ticker.nunique() if len(docs) else 0} companies")
    if args.only:
        docs = docs[docs.ticker.isin({t.upper() for t in args.only})]
    docs = docs[~docs.apply(lambda r: (r.accession, r.file) in done, axis=1)] if len(docs) else docs

    # size floor (your names always pass)
    floor = float(cfg.get("min_market_cap_musd", 300))
    caps = calls_watch.market_caps(sorted(set(docs.ticker) - names)) if len(docs) else {}
    if len(docs):
        docs = docs[docs.ticker.isin(names) | docs.ticker.map(lambda t: caps.get(t, 0) >= floor)]
    log("after size floor", "OK", f"{len(docs)} exhibits, {docs.ticker.nunique() if len(docs) else 0} companies (${floor:.0f}M+)")

    base = Baselines(set(docs.ticker) if len(docs) else set(), args.file)
    new_rows, t0, blocked = [], time.time(), 0
    for i, row in enumerate(docs.itertuples()):
        try:
            out, r = score_doc(row, base)
            if out:
                new_rows.append(out)
                write_company(out, r)
        except Exception as e:  # noqa: BLE001
            blocked += "403" in str(e)
            log(f"doc {row.ticker} {row.file}", "FAILED", f"{e} {traceback.format_exc()[-200:]}")
        if i % 25 == 0:
            print(f"  {i + 1}/{len(docs)} documents ({time.time() - t0:.0f}s)", flush=True)
    new = pd.DataFrame(new_rows)
    log("scored", "OK", f"{len(new)} documents with content, {time.time() - t0:.0f}s")

    hist = pd.concat([hist, new], ignore_index=True) if len(new) else hist
    if len(hist):
        hist = hist.drop_duplicates(["accession", "file"], keep="last").sort_values("filed")
        hist.to_csv(hist_path, index=False)
    recent = new[pd.to_datetime(new.filed) >= pd.Timestamp(TODAY - dt.timedelta(days=int(cfg.get("lookback_days", 8))))] \
        if len(new) else new
    if args.backfill or (len(new) and not len(recent)):
        recent = new[pd.to_datetime(new.filed) >= pd.Timestamp(TODAY - dt.timedelta(days=int(cfg.get("report_days", 14))))] \
            if len(new) else new
    show = pd.concat([recent, hist[hist.ticker.isin(names)]]) if len(hist) else recent
    moves = calls_watch.moves_since({r.ticker: r.filed for r in show.itertuples()}) if len(show) else {}
    bt = backtest(hist) if len(hist) else None
    write_latest(recent if len(recent) else pd.DataFrame(columns=new.columns if len(new) else []),
                 hist if len(hist) else pd.DataFrame(columns=["ticker", "filed"]), names, moves, bt, window, len(docs),
                 blocked)
    pd.DataFrame(LOG).to_csv(os.path.join(OUT, "run_log.csv"), mode="a", index=False,
                             header=not os.path.exists(os.path.join(OUT, "run_log.csv")))


if __name__ == "__main__":
    main()
