"""
live.py: reads the newest output of every other tracker in this repo and turns each finding
into a standard "signal event" row the fund can score:

    date, ticker, signal, strength (0-1), company, detail (plain English), link, source

Nothing here downloads anything except the SEC's public ticker list (to match bond issuer
names to stock tickers). Each tracker is read on its own; if one file is missing or its
format changed, that signal is skipped and the problem is logged, the rest still run.
"""
import os
import re

import numpy as np
import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DATA = os.path.join(ROOT, "data")
COLS = ["date", "ticker", "signal", "strength", "company", "detail", "link", "source"]


def _read(rel):
    p = os.path.join(DATA, rel)
    if not os.path.exists(p):
        raise FileNotFoundError(f"data/{rel} not found (has that tracker run yet?)")
    return pd.read_csv(p, low_memory=False)


def report_date(folder):
    """The date on line 1 of data/<folder>/LATEST.md (every tracker writes one there)."""
    p = os.path.join(DATA, folder, "LATEST.md")
    try:
        with open(p) as f:
            m = re.search(r"\d{4}-\d{2}-\d{2}", f.readline())
        return pd.Timestamp(m.group(0)) if m else None
    except OSError:
        return None


def _ev(rows):
    df = pd.DataFrame(rows, columns=COLS)
    if df.empty:
        return df
    df["date"] = pd.to_datetime(df["date"], errors="coerce", format="mixed").dt.normalize()
    df["ticker"] = df["ticker"].astype(str).str.upper().str.strip()
    df = df[df["ticker"].str.match(r"^[A-Z][A-Z0-9.\-]{0,6}$") & df["date"].notna()]
    df["strength"] = pd.to_numeric(df["strength"], errors="coerce").fillna(0).clip(0, 1)
    df["source"] = df["source"].fillna("live")
    return df


def _money(x):
    try:
        x = float(x)
    except (TypeError, ValueError):
        return "?"
    return f"${x / 1e6:,.1f}M" if abs(x) >= 1e6 else f"${x / 1e3:,.0f}k"


# ---------------------------------------------------------------------------
# One reader per tracker
# ---------------------------------------------------------------------------
def insider_clusters():
    df = _read("insiders/clusters.csv")
    rows = []
    for r in df.itertuples():
        n = int(r.n_insiders)
        boss = str(r.has_ceo_cfo) == "True"
        total = float(r.total_usd or 0)
        off = float(r.off_high) if pd.notna(r.off_high) else 0
        strength = 0.45 + 0.15 * max(0, n - 2) + 0.2 * boss + 0.1 * (total >= 1e6) + 0.1 * (off <= -30)
        dip = f", with the stock {abs(off):.0f}% below its 52-week high" if off <= -15 else ""
        detail = (f"{n} insiders ({r.titles}) bought {_money(total)} of stock between {r.first_trade} and "
                  f"{r.last_trade} at about ${float(r.avg_price):.2f}{dip}.")
        rows.append([r.run_date, r.ticker, "insider_cluster", min(strength, 1), r.company, detail,
                     f"http://openinsider.com/{r.ticker}", "insiders tracker"])
    return _ev(rows)


def activists(known_list):
    df = _read("activists/13d_history.csv")
    rows = []
    for r in df.itertuples():
        amend = str(r.amendment) == "True"
        known = isinstance(r.known_activist, str) and r.known_activist.strip()
        if amend and not known:
            continue
        if known:
            sig, st = "activist_13d", (0.5 if amend else 1.0)
            what = "added to / updated its activist 13D on" if amend else "disclosed a new 5%+ activist stake (13D) in"
            detail = f"{r.known_activist} ({r.investor}) {what} {r.company}, filed {r.filed}."
        else:
            sig, st = "stake_13d", 0.7
            detail = f"{r.investor} disclosed a new 5%+ stake with intent to influence (13D) in {r.company}, filed {r.filed}."
        rows.append([r.filed, r.ticker, sig, st, r.company, detail, r.link, "activists tracker"])
    return _ev(rows)


def screener():
    df = _read("screener/history.csv")
    rows = []
    for r in df.itertuples():
        s = str(r.screen)
        if s.startswith("Spinoff"):
            sig = "spinoff"
        elif s.startswith("Beaten"):
            sig = "beaten_grower"
        elif s.startswith("Earnings drop"):
            sig = "earnings_drop"
        else:
            continue        # insider buying and 13Ds come straight from their own trackers
        try:
            st = min(1.0, max(0.3, float(r.score) / 5))
        except (TypeError, ValueError):
            st = 0.6
        rows.append([r.run_date, r.ticker, sig, st, r.company, f"{s}: {r.detail}", r.link, "idea screen"])
    return _ev(rows)


def distress():
    df = _read("distress/ranking_latest.csv")
    when = report_date("distress")
    rows, bankrupt = [], {}
    for r in df.itertuples():
        sigs = str(r.signals)
        if "chapter11" in sigs:
            bankrupt[str(r.ticker).upper()] = "filed for Chapter 11 (distress tracker)"
            continue
        st = min(1.0, float(r.score) / 15)
        date = r.first_flagged if isinstance(r.first_flagged, str) else when
        rows.append([date, r.ticker, "distress", st, r.company,
                     f"Distress score {r.score} from SEC filings: {sigs.replace('_', ' ')}.",
                     f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={r.cik}", "distress tracker"])
    return _ev(rows), bankrupt


def redflags():
    df = _read("redflags/ranking_latest.csv")
    rows = []
    for r in df.itertuples():
        st = min(1.0, float(r.score) / 10)
        rows.append([r.first_flagged, r.ticker, "accounting_redflag", st, r.company,
                     f"Red-flag score {r.score} ({r.group_names}): {r.signs}.",
                     f"https://www.sec.gov/cgi-bin/browse-edgar?action=getcompany&CIK={r.ticker}&type=8-K",
                     "red flag scanner"])
    return _ev(rows)


def exits(days=14):
    """Exit-sign tracker (data/exits/events.csv): each graded filing -> the matching exit_* signal.
    All exit_* signals start as shadow signals (weight 0 in fund.yaml) until the backtest proves them."""
    df = _read("exits/events.csv")
    asof = report_date("exits") or pd.Timestamp.today()
    df = df[pd.to_datetime(df["filed"], errors="coerce") >= asof - pd.Timedelta(days=days)]
    rows = []
    for r in df.itertuples():
        tags = str(r.tags)
        sigs = []
        if r.kind == "finance_exit":
            sigs += ["exit_cfo_immediate"] if "effective immediately" in tags else []
            sigs += ["exit_cfo_interim"] if "interim" in tags else []
            sigs += ["exit_cfo_retire"] if "retirement" in tags else []
        elif r.kind == "auditor_change":
            sigs += ["exit_auditor_quit"] if "auditor quit" in tags else []
            sigs += ["exit_auditor_big4_out"] if "Big 4 replaced" in tags else []
        elif r.kind == "non_reliance":
            sigs.append("exit_nonreliance")
        elif r.kind == "late_filing":
            sigs.append("exit_late_10k" if "10-K" in str(r.role) else "exit_late_10q")
            if re.search(r"restatement|investigation|weak controls|auditor problem", tags):
                sigs.append("exit_late_review")
        elif r.kind == "fiscal_year_change":
            sigs.append("exit_fiscal_year")
        elif r.kind == "segment_change":
            sigs.append("exit_segment_recast")
        for sid in sigs:
            rows.append([r.filed, r.ticker, sid, min(1.0, float(r.severity) / 10), r.company,
                         f"{r.label} (severity {r.severity}): {tags}", r.url, "exit-sign tracker"])
    try:
        ch = _read("exits/chains_latest.csv")
        ch = ch[ch["classic"].astype(str).str.lower() == "true"]
        ch = ch[pd.to_datetime(ch["last"], errors="coerce") >= asof - pd.Timedelta(days=days)]
        for r in ch.itertuples():
            rows.append([r.last, r.ticker, "exit_chain", min(1.0, float(r.chain_score) / 20), r.company,
                         f"Exit chain (score {r.chain_score}): {r.steps}", r.link, "exit-sign tracker"])
    except FileNotFoundError:
        pass
    return _ev(rows)


def comment_letters(min_score=8):
    df = _read("comment_letters/ranking_latest.csv")
    rows = []
    for r in df.itertuples():
        if float(r.score or 0) < min_score:
            continue
        push = int(r.pushback or 0) > 0
        conc = str(r.concedes) == "True"
        if not (push or conc):
            continue
        st = min(1.0, float(r.score) / 20)
        how = "pushed back on the SEC" if push else "agreed to change its disclosure"
        detail = (f"SEC review of its {r.reviewed} ({r.rounds} round(s)) on {r.topics}; the company {how}. "
                  f"Last letter {r.last}.")
        rows.append([r.last, r.ticker, "comment_letter", st, r.company, detail, r.url, "comment letter tracker"])
    return _ev(rows)


def crowded_shorts(min_pct=15, min_rise_pts=1.0, min_dtc=4):
    df = _read("short_interest/market_latest.csv")
    when = report_date("short_interest")
    df = df[(pd.to_numeric(df["si_pct"], errors="coerce") >= min_pct)
            & (pd.to_numeric(df["si_pct_chg_pts"], errors="coerce") >= min_rise_pts)
            & (pd.to_numeric(df["dtc"], errors="coerce") >= min_dtc)
            & (pd.to_numeric(df["si_pct"], errors="coerce") <= 80)]     # above 80% is usually a data error
    rows = []
    for r in df.itertuples():
        st = min(1.0, float(r.si_pct) / 30)
        detail = (f"{float(r.si_pct):.0f}% of shares sold short (up {float(r.si_pct_chg_pts):.1f} pts in two weeks), "
                  f"{float(r.dtc):.0f} days to cover (FINRA, positions as of {r.date}).")
        rows.append([when or r.date, r.ticker, "crowded_short", st, r.name, detail,
                     f"https://finance.yahoo.com/quote/{r.ticker}", "short interest tracker"])
    return _ev(rows)


def lockups(asof):
    df = _read("events/events.csv")
    df = df[df["type"].astype(str).str.lower().str.startswith("lock-up")]
    rows = []
    for r in df.itertuples():
        exp = pd.Timestamp(r.date)
        if exp < asof - pd.Timedelta(days=7):
            continue
        under = "BELOW IPO PRICE" in str(r.title)
        trigger = exp - pd.Timedelta(days=14)        # start leaning short 2 weeks before
        detail = f"{r.title} on {exp.date()}" + (" (stock already trades below its IPO price)." if under else ".")
        rows.append([trigger, r.ticker, "lockup_expiry", 1.0 if under else 0.7, "", detail,
                     f"https://finance.yahoo.com/quote/{r.ticker}", "event calendar"])
    return _ev(rows)


# ---------------------------------------------------------------------------
# Analyst mood (earnings call lie detector, data/calls)
# ---------------------------------------------------------------------------
CALLS_WEB = "https://github.com/aidan-gersh/altdata-watchers/blob/main/data/calls/"
MOOD_DEFAULTS = {"sour_pct": 20, "warm_pct": 80, "warmup_calls": 1000}


def mood_table(mcfg=None):
    """Every scored earnings call we have (the call backtest's 12k+ calls plus the weekly scorer's
    cache), each with its analyst-mood percentile computed WITHOUT hindsight: a call is ranked only
    against calls held BEFORE it (the first `warmup_calls` calls are ranked against each other).
    pct 0 = the sourest analyst questions ever seen, 100 = the friendliest."""
    m = {**MOOD_DEFAULTS, **(mcfg or {})}
    frames = []
    for rel in ("calls/backtest_calls.csv", "calls/scores.csv"):
        p = os.path.join(DATA, rel)
        if os.path.exists(p):
            frames.append(pd.read_csv(p, low_memory=False))
    if not frames:
        raise FileNotFoundError("data/calls/backtest_calls.csv and scores.csv not found (has the call scorer run yet?)")
    keep = ["symbol", "fiscal_year", "fiscal_quarter", "report_date", "analyst_tone", "analyst_skeptic",
            "n_analysts", "n_questions"]
    df = pd.concat([f[[c for c in keep if c in f]] for f in frames], ignore_index=True)
    for c in keep[4:]:
        df[c] = pd.to_numeric(df[c], errors="coerce") if c in df else float("nan")
    df["report_date"] = pd.to_datetime(df["report_date"], errors="coerce", format="mixed").dt.normalize()
    df = df.dropna(subset=["report_date", "analyst_tone"])
    # the weekly cache is newer, so it wins over the backtest copy of the same call
    df = df.drop_duplicates(["symbol", "fiscal_year", "fiscal_quarter"], keep="last")
    df = df.sort_values("report_date").reset_index(drop=True)
    tone = df["analyst_tone"].to_numpy(dtype=float)
    dates = df["report_date"].to_numpy()
    warm = np.sort(tone[:int(m["warmup_calls"])])
    pct, nref = np.empty(len(df)), np.empty(len(df), dtype=int)
    # rank each call against all calls held BEFORE its date (same-day calls don't see each other)
    first_of_day = np.searchsorted(dates, dates, side="left")
    ref, ref_k = warm, -1
    for i in range(len(df)):
        k = int(first_of_day[i])
        if k >= len(warm) and k != ref_k:      # dates only go forward, so re-sort once per new day
            ref, ref_k = np.sort(tone[:k]), k
        r_ = warm if k < len(warm) else ref
        lo = np.searchsorted(r_, tone[i], side="left")
        hi = np.searchsorted(r_, tone[i], side="right")
        pct[i] = 100 * (lo + 0.5 * (hi - lo)) / max(len(r_), 1)
        nref[i] = len(r_)
    df["mood_pct"] = pct.round(1)
    df["mood_ref"] = nref
    return df


def mood_events(df, mcfg=None, source="call scorer"):
    """Calls in the sourest `sour_pct`% -> short signal analyst_sour; friendliest -> analyst_warm."""
    m = {**MOOD_DEFAULTS, **(mcfg or {})}
    sour, warm = float(m["sour_pct"]), float(m["warm_pct"])
    have_dd = set()
    dd_dir = os.path.join(DATA, "calls", "companies")
    if os.path.isdir(dd_dir):
        have_dd = {f[:-3] for f in os.listdir(dd_dir) if f.endswith(".md")}
    rows = []
    for r in df.itertuples():
        p = float(r.mood_pct)
        if p <= sour:
            sig, st = "analyst_sour", 0.5 + 0.5 * (sour - p) / sour
            how = f"sourer than {min(100 - p, 99):.0f}% of the {int(r.mood_ref):,} earlier calls we scored"
        elif p >= warm:
            sig, st = "analyst_warm", 0.5 + 0.5 * (p - warm) / (100 - warm)
            how = f"friendlier than {min(p, 99):.0f}% of the {int(r.mood_ref):,} earlier calls we scored"
        else:
            continue
        who = ""
        if pd.notna(getattr(r, "n_analysts", float("nan"))) and pd.notna(getattr(r, "n_questions", float("nan"))):
            who = f" ({int(r.n_analysts)} analysts, {int(r.n_questions)} questions)"
        skep = ""
        if sig == "analyst_sour" and pd.notna(getattr(r, "analyst_skeptic", float("nan"))) and r.analyst_skeptic > 0:
            skep = f"; skeptical words (\"push back\", \"help me understand\", \"disappointed\"...) {r.analyst_skeptic:.1f} per 1,000 words"
        detail = (f"On the Q{int(r.fiscal_quarter)} {int(r.fiscal_year)} earnings call ({r.report_date.date()}), the "
                  f"analysts' questions{who} were {how}: net tone {r.analyst_tone:+.1f} (positive minus negative "
                  f"words per 1,000; the typical call is about 0){skep}.")
        link = CALLS_WEB + (f"companies/{r.symbol}.md" if r.symbol in have_dd else "LATEST.md")
        rows.append([r.report_date, r.symbol, sig, min(st, 1.0), "", detail, link, source])
    return _ev(rows)


def analyst_mood(asof, cfg):
    """Live: calls from the last `hold_weeks` of the analyst_sour signal (older ones have faded)."""
    mcfg = cfg.get("analyst_mood", {})
    weeks = max(float(cfg["signals"].get(s, {}).get("hold_weeks", 13)) for s in ("analyst_sour", "analyst_warm"))
    df = mood_table(mcfg)
    df = df[df["report_date"] >= asof - pd.Timedelta(weeks=weeks)]
    return mood_events(df, mcfg)


def exclusions(asof, bankrupt_extra=None):
    """{ticker: reason} for names the fund refuses to trade: pending merger targets and
    bankrupt companies."""
    out = dict(bankrupt_extra or {})
    try:
        d = _read("deals/deals.csv")
        # targets only: a cash/stock price per share is quoted for the TARGET's shares; going-private
        # deals and tender offers are always about the target. (Acquirers stay tradable.)
        types = d["deal_types"].astype(str)
        d = d[types.str.contains("going_private|tender", regex=True)
              | (types.str.contains("merger_agreement") & pd.to_numeric(d["per_share"], errors="coerce").notna())]
        d = d[pd.to_datetime(d["filed"], errors="coerce", format="mixed") >= asof - pd.Timedelta(weeks=26)]
        for r in d.itertuples():
            if isinstance(r.ticker, str) and r.ticker:
                out[r.ticker.upper()] = f"in a pending merger / buyout (8-K filed {r.filed}): the stock just tracks the deal price"
    except Exception:   # noqa: BLE001
        pass
    try:
        s = _read("distress/signals.csv")
        s = s[(s["signal"] == "chapter11") & (pd.to_datetime(s["filed"], errors="coerce", format="mixed") >= asof - pd.Timedelta(weeks=52))]
        for r in s.itertuples():
            if isinstance(r.ticker, str) and r.ticker:
                out[r.ticker.upper()] = f"filed for Chapter 11 ({r.filed}): shares are usually wiped out and hard to trade"
    except Exception:   # noqa: BLE001
        pass
    return out


# ---------------------------------------------------------------------------
# Bond issuers -> stock tickers (for the credit-leads-equity signals)
# ---------------------------------------------------------------------------
SUFFIX = re.compile(r"\b(INC|INCORPORATED|CORP|CORPORATION|CO|COMPANY|LLC|L\.?L\.?C|LTD|LIMITED|PLC|SA|S A|AG|NV|N V|LP|L P|"
                    r"HLDGS?|HOLDINGS?|GROUP|GRP|THE|NEW|DEL|DE|INTL|INTERNATIONAL|CAP|CAPITAL|FIN|FINANCE|FDG|FUNDING|"
                    r"ISSUER|ESCROW|MERGER SUB|SUB|CL A|CLASS A)\b")


def norm_name(s):
    s = str(s).upper().replace("&", " AND ")
    s = re.sub(r"/[A-Z]{2,3}/?", " ", s)
    s = re.sub(r"[^A-Z0-9 ]", " ", s)
    s = SUFFIX.sub(" ", s)
    return re.sub(r"\s+", " ", s).strip()


def issuer_matcher(sec_tickers):
    """sec_tickers: DataFrame with columns ticker, title (from sec.gov/files/company_tickers.json).
    Returns a function issuer name -> ticker (or None). Exact match on the cleaned-up name
    only, so 'HERTZ CORP' -> HTZ but nothing fuzzy that could pin bonds on the wrong stock."""
    m = {}
    for r in sec_tickers.itertuples():
        k = norm_name(r.title)
        if k and k not in m:
            m[k] = str(r.ticker).upper()

    def f(issuer):
        k = norm_name(issuer)
        return m.get(k) if len(k) >= 3 else None
    return f


def bond_signals(match, asof, min_drop=5.0):
    rows = []
    iss = _read("bonds/issuers_latest.csv")
    when = report_date("bonds") or asof
    iss["wk"] = pd.to_numeric(iss["wk_change_pts"], errors="coerce")
    for r in iss[iss["wk"] <= -min_drop].itertuples():
        t = match(r.issuer)
        if not t:
            continue
        detail = (f"Bonds of {r.issuer} fell {abs(r.wk):.1f} points this week (median price now {r.median_price:.0f}; "
                  f"ratings {r.moodys}/{r.sp}). Ladder: {r.ladder}")
        rows.append([when, t, "bonds_falling", min(1.0, abs(r.wk) / 15), r.issuer, detail,
                     "https://www.finra.org/finra-data/fixed-income/corp-and-agency", "bond tracker"])
    try:
        ch = _read("bonds/rating_changes.csv")
        ch = ch[(ch["direction"] == "Downgrade") &
                (pd.to_datetime(ch["rating_date"], errors="coerce", format="mixed") >= asof - pd.Timedelta(days=45))]
        for r in ch.itertuples():
            t = match(r.issuer)
            if not t:
                continue
            rows.append([r.rating_date, t, "credit_downgrade", 0.8, r.issuer,
                         f"{r.agency} cut {r.issuer} from {r.old} to {r.new} on {r.rating_date} (bond price {r.price}).",
                         "https://www.finra.org/finra-data/fixed-income/corp-and-agency", "bond tracker"])
    except Exception:   # noqa: BLE001
        pass
    return _ev(rows)


# ---------------------------------------------------------------------------
def collect(asof, cfg, sec_tickers=None, log=print):
    """All live signal events + exclusions. Returns (events, excluded, status rows)."""
    status, frames, bankrupt = [], [], {}
    known = []
    try:
        import yaml
        with open(os.path.join(ROOT, "smartmoney.yaml")) as f:
            known = (yaml.safe_load(f) or {}).get("activists", {}).get("known_activists", [])
    except Exception:   # noqa: BLE001
        pass
    readers = [("insider clusters", insider_clusters), ("activists / 13D", lambda: activists(known)),
               ("idea screen", screener), ("distress", None), ("red flags", redflags),
               ("comment letters", comment_letters), ("exit signs", exits), ("short interest", crowded_shorts),
               ("lock-ups", lambda: lockups(asof)),
               ("analyst mood (earnings calls)", lambda: analyst_mood(asof, cfg))]
    if sec_tickers is not None and len(sec_tickers):
        readers.append(("bond prices + rating cuts", lambda: bond_signals(issuer_matcher(sec_tickers), asof)))
    for name, fn in readers:
        try:
            if name == "distress":
                df, bankrupt = distress()
            else:
                df = fn()
            frames.append(df)
            status.append((f"live: {name}", "PASS", f"{len(df)} signal events"))
        except Exception as e:   # noqa: BLE001
            status.append((f"live: {name}", "FAIL", f"{type(e).__name__}: {e}"[:200]))
            log(f"[FAIL] live {name}: {e}")
    ev = pd.concat([f for f in frames if len(f)], ignore_index=True) if any(len(f) for f in frames) \
        else pd.DataFrame(columns=COLS)
    ex = exclusions(asof, bankrupt)
    for t in cfg.get("exclude", {}).get("tickers", []) or []:
        ex[str(t).upper()] = "blocked by hand in fund.yaml"
    if not cfg.get("exclude", {}).get("merger_targets", True):
        ex = {k: v for k, v in ex.items() if "merger" not in v}
    if not cfg.get("exclude", {}).get("bankrupt", True):
        ex = {k: v for k, v in ex.items() if "Chapter 11" not in v}
    return ev, ex, status
