"""
engine.py: the brain of the paper fund. Pure math on tables, no internet, so it can be tested
offline (examples/test_fund.py) and is shared by the live fund and the backtest.

THE IDEA IN PLAIN WORDS
    1. Every signal event (e.g. "3 insiders bought CLF on Dec 10") has a side (long or short),
       a strength between 0 and 1, and a weight from fund.yaml. Its pull on the stock fades in
       a straight line to zero over the signal's hold_weeks.
    2. A stock's SCORE = the sum of its signals' pulls (longs count +, shorts count -). If the
       same signal fires several times for one stock, only the strongest copy counts, so a
       tracker re-flagging the same name every week doesn't double count.
    3. The highest positive scores become longs, the most negative become shorts, sized in
       proportion to their score, with caps per name, liquidity rules and stop-losses.
    4. The NAV (net asset value, i.e. the fund's worth) is computed from daily closing prices:
       trades happen at the close of the first trading day on/after each Monday decision, so
       the fund never uses a price it couldn't have traded at.
"""
import math

import numpy as np
import pandas as pd

SIDE = {"long": 1, "short": -1}


# ---------------------------------------------------------------------------
# 1. Scores
# ---------------------------------------------------------------------------
def signal_table(cfg, tilts=None):
    """One row per signal: side (+1/-1), weight (after the backtest tilt), hold in days."""
    rows = []
    for sid, s in cfg["signals"].items():
        tilt = (tilts or {}).get(sid, 1.0)
        rows.append(dict(signal=sid, label=s.get("label", sid), side=SIDE[s["side"]],
                         weight=float(s.get("weight", 0)) * tilt, base_weight=float(s.get("weight", 0)),
                         tilt=tilt, hold_days=7 * float(s.get("hold_weeks", 13))))
    return pd.DataFrame(rows).set_index("signal")


def score_book(events, asof, sigtab):
    """
    Every stock's score on date `asof` (a Timestamp). Returns one row per ticker:
        net      the total score (+ = long, - = short)
        parts    list of dicts (signal, contrib, strength, date, detail, link) behind the score
    """
    if events is None or events.empty:
        return pd.DataFrame(columns=["ticker", "net", "parts"])
    ev = events[events["signal"].isin(sigtab.index) & (events["date"] <= asof)].copy()
    if ev.empty:
        return pd.DataFrame(columns=["ticker", "net", "parts"])
    st = sigtab.loc[ev["signal"]]
    age = (asof - ev["date"]).dt.days.to_numpy(dtype=float)
    hold = st["hold_days"].to_numpy()
    fade = np.clip(1 - age / hold, 0, 1)
    ev["contrib"] = st["side"].to_numpy() * st["weight"].to_numpy() * ev["strength"].clip(0, 1).to_numpy() * fade
    ev["age_days"] = age
    ev = ev[(fade > 0)]
    ev = ev[ev["contrib"].abs() > 1e-9]
    if ev.empty:
        return pd.DataFrame(columns=["ticker", "net", "parts"])
    # strongest copy of each (ticker, signal)
    ev["abs"] = ev["contrib"].abs()
    ev = ev.sort_values("abs", ascending=False).drop_duplicates(["ticker", "signal"])
    out = []
    for t, g in ev.groupby("ticker", sort=False):
        parts = [dict(signal=r.signal, contrib=float(r.contrib), strength=float(r.strength), date=r.date,
                      age_days=int(r.age_days), detail=str(r.detail), link=str(r.link),
                      company=str(getattr(r, "company", "") or ""))
                 for r in g.itertuples()]
        out.append(dict(ticker=t, net=float(g["contrib"].sum()), parts=parts))
    return pd.DataFrame(out)


# ---------------------------------------------------------------------------
# 2. Sizing
# ---------------------------------------------------------------------------
def cap_weights(scores, gross, cap):
    """Weights in proportion to score, adding up to `gross`, none above `cap`. Money that
    can't be placed because every name is at its cap stays in cash."""
    s = pd.Series(scores, dtype=float).abs()
    if s.sum() <= 0:
        return s * 0
    w = s / s.sum() * gross
    for _ in range(60):
        over = w > cap + 1e-12
        if not over.any():
            break
        excess = (w[over] - cap).sum()
        w[over] = cap
        free = w < cap - 1e-12
        if not free.any():
            break
        w[free] += excess * w[free] / w[free].sum()
    return w


# ---------------------------------------------------------------------------
# 3. The weekly decision
# ---------------------------------------------------------------------------
def last_before(series, day):
    """Last value strictly before `day` (what we knew Monday morning before the open)."""
    s = series[series.index < day].dropna()
    return (s.index[-1], float(s.iloc[-1])) if len(s) else (None, None)


def first_on_or_after(series, day):
    s = series[series.index >= day].dropna()
    return (s.index[0], float(s.iloc[0])) if len(s) else (None, None)


def decide(asof, scores, close, dollar_vol, holdings, cooldown, excluded, cfg):
    """
    Build the target portfolio for Monday `asof`.
        scores      score_book() output
        close       daily closes (columns = tickers); only data BEFORE asof is used
        dollar_vol  20-day average $ volume, same shape
        holdings    {ticker: dict(side, entry_date, entry_px, weight)} currently held
        cooldown    {ticker: Timestamp until which we won't re-enter (after a stop)}
        excluded    {ticker: reason} names we refuse to trade this week
    Returns (targets DataFrame, actions list, new cooldown dict).
    targets columns: ticker, side, weight (of the equity sleeve, signed), score, parts
    """
    e = cfg["equity"]
    cooldown = {t: d for t, d in cooldown.items() if d > asof}
    actions = []
    stopped = {}
    # --- stop-losses on what we hold ---
    for t, h in holdings.items():
        if t not in close:
            continue
        _, px = last_before(close[t], asof)
        if px is None or not h.get("entry_px"):
            continue
        r = px / h["entry_px"] - 1
        if h["side"] == "long" and r <= e["stop_loss_long"]:
            stopped[t] = f"stop-loss: down {r:.0%} since we bought at ${h['entry_px']:.2f} (limit {e['stop_loss_long']:.0%})"
        if h["side"] == "short" and r >= e["stop_loss_short"]:
            stopped[t] = f"stop-loss: up {r:.0%} against us since we shorted at ${h['entry_px']:.2f} (limit +{e['stop_loss_short']:.0%})"
    for t in stopped:
        cooldown[t] = asof + pd.Timedelta(weeks=e.get("cooldown_weeks", 4))

    why_not = {}   # ticker -> reason it's not held (for exit explanations)
    cand = []
    for r in scores.itertuples() if len(scores) else []:
        t = r.ticker
        side = "long" if r.net > 0 else "short"
        if abs(r.net) < e["min_score"]:
            why_not[t] = f"score {r.net:+.2f} is below the {e['min_score']:.2f} bar"
            continue
        if t in excluded:
            why_not[t] = excluded[t]
            continue
        if t in stopped:
            why_not[t] = stopped[t]
            continue
        if t in cooldown:
            why_not[t] = f"cooling off after a stop-loss until {cooldown[t].date()}"
            continue
        if t not in close:
            why_not[t] = "no price data (Yahoo doesn't know this ticker)"
            continue
        _, px = last_before(close[t], asof)
        dv = None
        if t in dollar_vol:
            _, dv = last_before(dollar_vol[t], asof)
        if px is None:
            why_not[t] = "no recent price"
            continue
        minp = e["min_price_long"] if side == "long" else e["min_price_short"]
        mindv = e["min_dollar_volume_long"] if side == "long" else e["min_dollar_volume_short"]
        if px < minp:
            why_not[t] = f"price ${px:.2f} is below the ${minp:.0f} minimum for a {side}"
            continue
        if dv is not None and not math.isnan(dv) and dv < mindv:
            why_not[t] = f"too illiquid: ${dv / 1e6:.1f}M traded a day (need ${mindv / 1e6:.0f}M for a {side})"
            continue
        cand.append(dict(ticker=t, side=side, score=float(r.net), parts=r.parts, px=px))
    c = pd.DataFrame(cand)
    targets = []
    if len(c):
        for side, gross, n, cap in (("long", e["long_gross"], e["max_longs"], e["max_long_weight"]),
                                    ("short", e["short_gross"], e["max_shorts"], e["max_short_weight"])):
            g = c[c["side"] == side].copy()
            g["abs"] = g["score"].abs()
            g = g.sort_values("abs", ascending=False)
            for t in g["ticker"].iloc[n:]:
                why_not[t] = f"ranked below the top {n} {side}s this week"
            g = g.head(n)
            if g.empty:
                continue
            w = cap_weights(g.set_index("ticker")["abs"], gross, cap)
            for r in g.itertuples():
                targets.append(dict(ticker=r.ticker, side=side, weight=float(w[r.ticker]) * SIDE[side],
                                    score=r.score, parts=r.parts, px=r.px))
    tg = pd.DataFrame(targets, columns=["ticker", "side", "weight", "score", "parts", "px"])

    # --- what changed, with reasons ---
    new = {r.ticker: r for r in tg.itertuples()}
    for t, h in holdings.items():
        if t in new and new[t].side == h["side"]:
            dw = abs(new[t].weight) - abs(h["weight"])
            if abs(dw) >= 0.015:
                actions.append(dict(date=asof, ticker=t, action="ADD" if dw > 0 else "TRIM", side=h["side"],
                                    weight=new[t].weight, prev_weight=h["weight"], score=new[t].score,
                                    reason=("signal got stronger" if dw > 0 else "signal is fading or other names are stronger"),
                                    parts=new[t].parts))
            continue
        reason = stopped.get(t) or why_not.get(t) or "no live signal left (all its evidence has aged out)"
        actions.append(dict(date=asof, ticker=t, action="SELL" if h["side"] == "long" else "COVER", side=h["side"],
                            weight=0.0, prev_weight=h["weight"], score=None, reason=reason, parts=[],
                            entry_date=h.get("entry_date"), entry_px=h.get("entry_px")))
    for t, r in new.items():
        if t in holdings and holdings[t]["side"] == r.side:
            continue
        actions.append(dict(date=asof, ticker=t, action="BUY" if r.side == "long" else "SHORT", side=r.side,
                            weight=r.weight, prev_weight=0.0, score=r.score, reason="new signal", parts=r.parts))
    return tg, actions, cooldown


# ---------------------------------------------------------------------------
# 4. Running the weekly decisions through time (used by the backtest, and by the live fund
#    one week at a time)
# ---------------------------------------------------------------------------
def roll_holdings(holdings, targets, asof, close):
    """After a decision: who we hold now, with entry date/price for new positions (the close of
    the first trading day on/after asof). Entry price may be unknown yet for a brand-new trade
    (live run on a Monday morning); it's filled in on the next run."""
    out = {}
    for r in targets.itertuples():
        old = holdings.get(r.ticker)
        if old and old["side"] == r.side:
            h = dict(old, weight=r.weight)
            if not h.get("entry_px") and r.ticker in close:
                d, p = first_on_or_after(close[r.ticker], pd.Timestamp(h["entry_date"]))
                h["entry_px"] = p
            out[r.ticker] = h
            continue
        p = None
        if r.ticker in close:
            _, p = first_on_or_after(close[r.ticker], asof)
        out[r.ticker] = dict(side=r.side, entry_date=asof, entry_px=p, weight=r.weight)
    return out


def run_decisions(events, dates, close, dollar_vol, excluded_fn, cfg, sigtab, holdings=None, cooldown=None):
    """Run decide() for each Monday in `dates`. Returns (rebalances DataFrame, actions DataFrame,
    final holdings, final cooldown). excluded_fn(asof) -> {ticker: reason}."""
    holdings = dict(holdings or {})
    cooldown = dict(cooldown or {})
    rebs, acts = [], []
    for d in dates:
        sc = score_book(events, d, sigtab)
        tg, ac, cooldown = decide(d, sc, close, dollar_vol, holdings, cooldown, excluded_fn(d), cfg)
        for r in tg.itertuples():
            rebs.append(dict(date=d, ticker=r.ticker, side=r.side, weight=r.weight, score=r.score,
                             signals=";".join(f"{p['signal']}:{p['contrib']:+.3f}" for p in r.parts)))
        if tg.empty:
            rebs.append(dict(date=d, ticker="CASH", side="", weight=0.0, score=0.0, signals=""))
        for a in ac:
            a = dict(a)
            a["signals"] = ";".join(f"{p['signal']}:{p['contrib']:+.3f}" for p in a.pop("parts", []))
            acts.append(a)
        holdings = roll_holdings(holdings, tg, d, close)
    return pd.DataFrame(rebs), pd.DataFrame(acts), holdings, cooldown


# ---------------------------------------------------------------------------
# 5. NAV from a list of weekly target portfolios
# ---------------------------------------------------------------------------
def parse_signals(s):
    out = {}
    for part in str(s or "").split(";"):
        if ":" in part:
            k, v = part.split(":", 1)
            try:
                out[k] = float(v)
            except ValueError:
                pass
    return out


def simulate(rebal, close, cfg, end=None, bench=None):
    """
    Daily NAV (starting at 1.0) of the equity sleeve.
        rebal: rows (date, ticker, side, weight[signed], signals) for each decision date
    Returns (nav Series, periods DataFrame). periods = one row per position per holding period
    with its return and its contribution to the fund (for attribution).
    Rules: trade at the close of the first trading day on/after the decision date; between
    decisions positions drift with prices (buy-and-hold); trading costs on turnover; shorts
    pay a borrow fee. Cash earns nothing (conservative).
    """
    e = cfg["equity"]
    tc = e["trading_cost_bps"] / 1e4
    borrow_daily = e["borrow_cost_bps_per_year"] / 1e4 / 252
    hard_daily = e.get("borrow_cost_hard_bps_per_year", e["borrow_cost_bps_per_year"]) / 1e4 / 252
    hard_sigs = set(e.get("hard_to_borrow_signals", []))
    idx = close.index
    if end is not None:
        idx = idx[idx <= end]
    if rebal is None or rebal.empty or len(idx) == 0:
        return pd.Series(dtype=float), pd.DataFrame()
    dates = sorted(pd.to_datetime(rebal["date"], format="mixed").unique())
    entries = []
    for d in dates:
        pos = idx.searchsorted(pd.Timestamp(d))
        if pos < len(idx):
            entries.append((pd.Timestamp(d), pos))
    nav = pd.Series(np.nan, index=idx)
    periods = []
    v = 1.0
    prev_w = {}       # drifted signed weights going into the next rebalance
    start_pos = entries[0][1] if entries else len(idx)
    nav.iloc[:start_pos] = np.nan
    for k, (d, p0) in enumerate(entries):
        p1 = entries[k + 1][1] if k + 1 < len(entries) else len(idx) - 1
        if k + 1 < len(entries) and p1 <= p0:
            continue          # two decisions mapped to the same trading day: keep the later one
        g = rebal[pd.to_datetime(rebal["date"], format="mixed") == d]
        g = g[g["ticker"] != "CASH"]
        w, px0, sig = {}, {}, {}
        for r in g.itertuples():
            if r.ticker not in close:
                continue
            p = close[r.ticker].iloc[p0]
            if pd.isna(p):     # no price on the entry day: try the last known price
                s = close[r.ticker].iloc[:p0 + 1].dropna()
                if s.empty:
                    continue
                p = s.iloc[-1]
            w[r.ticker] = float(r.weight)
            px0[r.ticker] = float(p)
            sig[r.ticker] = parse_signals(r.signals)
        turnover = sum(abs(w.get(t, 0) - prev_w.get(t, 0)) for t in set(w) | set(prev_w))
        v *= (1 - tc * turnover)
        nav.iloc[p0] = v
        v0 = v
        # borrow fee: normal names pay the base rate; distressed / crowded names are "hard to
        # borrow" and pay much more (in real life often 10-50%+ a year)
        borrow_rate = sum(-x * (hard_daily if (set(sig[t]) & hard_sigs or px0[t] < 10) else borrow_daily)
                          for t, x in w.items() if x < 0)
        seg = close.iloc[p0:p1 + 1][list(w)].ffill() if w else None
        for j in range(p0 + 1, p1 + 1):
            pnl = 0.0
            if w:
                rel = seg.iloc[j - p0] / pd.Series(px0) - 1
                pnl = float((rel * pd.Series(w)).sum())
            borrow = borrow_rate * (j - p0)
            nav.iloc[j] = v0 * (1 + pnl - borrow)
        v = nav.iloc[p1] if p1 > p0 else v0
        # drifted weights going into the next decision
        prev_w = {}
        if w:
            last = seg.iloc[-1]
            for t, x in w.items():
                gross_val = x * (last[t] / px0[t]) * v0
                prev_w[t] = gross_val / v if v else 0
        rb = 0.0
        if bench is not None and p1 > p0:
            b0, b1 = bench.get(idx[p0]), bench.get(idx[p1])
            rb = float(b1 / b0 - 1) if b0 and b1 and not (pd.isna(b0) or pd.isna(b1)) else 0.0
        for t, x in w.items():
            last_px = seg[t].iloc[-1] if len(seg) else float("nan")
            r_ = 0.0 if pd.isna(last_px) else float(last_px / px0[t] - 1)
            periods.append(dict(start=idx[p0], end=idx[p1], ticker=t, weight=x, ret=float(r_), bench_ret=rb,
                                contrib=float(x * r_ * v0), contrib_xs=float(x * (r_ - rb) * v0),
                                nav_start=v0, signals=sig[t]))
    nav = nav.ffill().dropna()
    return nav, pd.DataFrame(periods)


# ---------------------------------------------------------------------------
# 6. Attribution: which signals made or lost the money
# ---------------------------------------------------------------------------
def attribution(periods):
    """Split each position's profit between the signals behind it, in proportion to how much
    each signal contributed to the position's score (same-direction signals only)."""
    rows = []
    for r in periods.itertuples() if len(periods) else []:
        sig = {k: v for k, v in (r.signals or {}).items() if np.sign(v) == np.sign(r.weight)}
        tot = sum(abs(v) for v in sig.values())
        if not tot:
            continue
        for k, v in sig.items():
            share = abs(v) / tot
            if r.end <= r.start:
                continue        # position not marked yet (entered at today's close)
            xs = getattr(r, "contrib_xs", r.contrib)
            rows.append(dict(signal=k, ticker=r.ticker, start=r.start, contrib=r.contrib * share,
                             contrib_xs=xs * share, side="long" if r.weight > 0 else "short",
                             win=((r.ret - getattr(r, "bench_ret", 0.0)) * np.sign(r.weight)) > 0))
    a = pd.DataFrame(rows)
    if a.empty:
        return pd.DataFrame(columns=["signal", "positions", "names", "contrib_pct", "xs_pct", "win_rate"])
    out = a.groupby("signal").agg(positions=("ticker", "size"), names=("ticker", "nunique"),
                                  contrib_pct=("contrib", lambda x: 100 * x.sum()),
                                  xs_pct=("contrib_xs", lambda x: 100 * x.sum()),
                                  win_rate=("win", "mean")).reset_index()
    return out.sort_values("xs_pct", ascending=False)


# ---------------------------------------------------------------------------
# 7. Event study: does each signal, on its own, beat the S&P afterwards?
# ---------------------------------------------------------------------------
def forward_returns(events, close, bench, horizons, bench2=None):
    """For each event: buy at the close of the first trading day AFTER the event date (the
    filing may have come out after the close), hold h trading days, compare with SPY."""
    idx = close.index
    b = bench.reindex(idx).ffill()
    b2 = bench2.reindex(idx).ffill() if bench2 is not None else None
    rows = []
    for r in events.itertuples():
        if r.ticker not in close:
            rows.append(dict(i=r.Index, missing=True))
            continue
        p = idx.searchsorted(pd.Timestamp(r.date), side="right")
        if p >= len(idx):
            rows.append(dict(i=r.Index, missing=False, pending=True))
            continue
        s = close[r.ticker]
        p0 = s.iloc[p]
        if pd.isna(p0):
            s2 = s.iloc[p:p + 5].dropna()
            if s2.empty:
                rows.append(dict(i=r.Index, missing=True))
                continue
            p = idx.get_loc(s2.index[0])
            p0 = s2.iloc[0]
        out = dict(i=r.Index, missing=False, entry=idx[p], entry_px=float(p0))
        for h in horizons:
            q = p + h
            if q >= len(idx):
                continue
            s_end = s.iloc[p:q + 1].dropna()
            if s_end.empty:
                continue
            # if the stock stopped trading (delisted), use its last price
            out[f"ret_{h}"] = float(s_end.iloc[-1] / p0 - 1)
            out[f"xs_{h}"] = out[f"ret_{h}"] - float(b.iloc[q] / b.iloc[p] - 1)
            if b2 is not None:
                out[f"xspy_{h}"] = out[f"ret_{h}"] - float(b2.iloc[q] / b2.iloc[p] - 1)
        rows.append(out)
    fr = pd.DataFrame(rows).set_index("i")
    return events.join(fr)


def tstat(x):
    x = pd.Series(x).dropna()
    if len(x) < 3 or x.std() == 0:
        return float("nan")
    return float(x.mean() / (x.std(ddof=1) / math.sqrt(len(x))))


def winsor(x, q=0.01):
    x = pd.Series(x).dropna()
    if len(x) < 20:
        return x
    lo, hi = x.quantile(q), x.quantile(1 - q)
    return x.clip(lo, hi)


def event_study(fr, sigtab, horizons):
    """Summary per signal: how many events, average and median excess return vs SPY (signed so
    that + = the signal worked: for a short signal, the stock LAGGING the S&P is a win), hit
    rate, and a t-stat (above ~2 = unlikely to be luck)."""
    rows = []
    for sid, g in fr.groupby("signal"):
        side = sigtab.loc[sid, "side"] if sid in sigtab.index else 1
        row = dict(signal=sid, events=len(g), priced=int((~g["missing"].fillna(True).astype(bool)).sum()),
                   tickers=g["ticker"].nunique())
        for h in horizons:
            col = f"xs_{h}"
            if col not in g:
                continue
            x = side * g[col].dropna()
            xw = winsor(x)
            row[f"n_{h}"] = len(x)
            row[f"edge_{h}"] = float(xw.mean()) if len(x) else float("nan")
            row[f"median_{h}"] = float(x.median()) if len(x) else float("nan")
            row[f"hit_{h}"] = float((x > 0).mean()) if len(x) else float("nan")
            row[f"t_{h}"] = tstat(xw)
            if f"xspy_{h}" in g:
                row[f"spy_edge_{h}"] = float(winsor(side * g[f"xspy_{h}"].dropna()).mean())
        rows.append(row)
    return pd.DataFrame(rows)


def tilts_from_study(study, cfg, horizon=63):
    """Turn the event study into weight multipliers for the LIVE fund: 1 + t/4, clipped."""
    b = cfg["backtest"]
    out = {}
    for r in study.itertuples() if len(study) else []:
        n = getattr(r, f"n_{horizon}", 0) or 0
        t = getattr(r, f"t_{horizon}", float("nan"))
        if n < b["min_events_for_tilt"] or t is None or math.isnan(t):
            continue
        out[r.signal] = float(np.clip(1 + t / 4, b["min_tilt"], b["max_tilt"]))
    return out


# ---------------------------------------------------------------------------
# 8. Performance statistics
# ---------------------------------------------------------------------------
def perf_stats(nav, bench):
    """Total return, annualised return and volatility, Sharpe, worst drawdown, beta and alpha
    vs the benchmark, using daily values."""
    nav = nav.dropna()
    if len(nav) < 2:
        return {}
    b = bench.reindex(nav.index).ffill()
    r = nav.pct_change().dropna()
    rb = b.pct_change().reindex(r.index).fillna(0)
    years = max((nav.index[-1] - nav.index[0]).days / 365.25, 1 / 365.25)
    tot = nav.iloc[-1] / nav.iloc[0] - 1
    btot = b.iloc[-1] / b.iloc[0] - 1
    vol = r.std() * math.sqrt(252)
    out = dict(start=nav.index[0].date(), end=nav.index[-1].date(), days=len(r), total=tot, bench_total=btot,
               cagr=(1 + tot) ** (1 / years) - 1 if years > 0.5 else float("nan"),
               bench_cagr=(1 + btot) ** (1 / years) - 1 if years > 0.5 else float("nan"),
               vol=vol, sharpe=(r.mean() * 252) / vol if vol else float("nan"),
               max_dd=float((nav / nav.cummax() - 1).min()),
               bench_max_dd=float((b / b.cummax() - 1).min()))
    if len(r) > 20 and rb.var() > 0:
        beta = float(np.cov(r, rb)[0, 1] / rb.var())
        out["beta"] = beta
        out["alpha"] = float((r.mean() - beta * rb.mean()) * 252)
        out["corr"] = float(r.corr(rb))
    return out
