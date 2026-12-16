"""report.py: writes the fund's pages. Everything a human reads comes from here.

    data/fund/LATEST.md      this week: scoreboard, trades with reasons, the book, which signals work
    data/fund/TRADES.md      the full trade journal, newest first, every trade with its reason
    data/fund/performance.png, backtest.png   charts (shown inside the markdown on github.com)
    docs/index.html          the same as a single web page (works with GitHub Pages if turned on)
"""
import base64
import math
import os

import pandas as pd

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "fund")


def pct(x, signed=True, nd=1):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "n/a"
    return f"{x * 100:+.{nd}f}%" if signed else f"{x * 100:.{nd}f}%"


def num(x, nd=2):
    if x is None or (isinstance(x, float) and math.isnan(x)):
        return "n/a"
    return f"{x:.{nd}f}"


def cell(s, n=220):
    s = str(s if s is not None else "").replace("|", "/").replace("\n", " ").strip()
    return s if len(s) <= n else s[:n - 1] + "…"


def verdict(t, n, min_n=30):
    if n is None or n < 10 or t is None or (isinstance(t, float) and math.isnan(t)):
        return "Too few events"
    if t >= 2:
        return "**Works**" + ("" if n >= min_n else " (small sample)")
    if t >= 1:
        return "Promising"
    if t > -1:
        return "No edge so far"
    return "**Backfires**"


# ---------------------------------------------------------------------------
# charts
# ---------------------------------------------------------------------------
def chart(series, path, title, ylabel="Growth of $1"):
    """series: {label: pd.Series}. Clean, sell-side looking line chart."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    fig, ax = plt.subplots(figsize=(9, 4.2), dpi=130)
    colors = ["#00274C", "#9A9A9A", "#C9A227", "#7A1F1F"]   # navy, grey, maize, red
    for i, (lab, s) in enumerate(series.items()):
        s = s.dropna()
        if len(s) < 2:
            continue
        ax.plot(s.index, s / s.iloc[0], label=lab, color=colors[i % len(colors)],
                lw=2.2 if i == 0 else 1.4)
    ax.axhline(1, color="#DDDDDD", lw=0.8, zorder=0)
    for side in ("top", "right"):
        ax.spines[side].set_visible(False)
    ax.set_title(title, loc="left", fontsize=12, fontweight="bold", color="#222222")
    ax.set_ylabel(ylabel, fontsize=9, color="#555555")
    ax.tick_params(labelsize=8, colors="#555555")
    ax.legend(frameon=False, fontsize=8, loc="upper left")
    ax.grid(axis="y", color="#EEEEEE")
    fig.tight_layout()
    fig.savefig(path)
    plt.close(fig)
    return path


# ---------------------------------------------------------------------------
# trade explanations
# ---------------------------------------------------------------------------
def explain(a, cfg, study, labels):
    """Plain-English paragraph for one trade (dict from engine.decide or credit.step)."""
    act = a["action"]
    sleeve = a.get("sleeve", "equity")
    t = a.get("ticker") or ""
    head = a.get("instrument") or t
    w = a.get("weight") or 0
    pw = a.get("prev_weight") or 0
    lines = []
    if sleeve == "credit":
        size = f"{abs(w if act == 'BUY' else pw) * 100:.0f}% of the bond sleeve"
        lines.append(f"**{act} {head}** ({size})")
        lines.append(f"- Why: {a['reason']}")
        if a.get("detail") and act == "BUY":
            lines.append(f"- Evidence: {cell(a['detail'], 600)}")
        if act == "BUY":
            c = cfg["credit"]
            lines.append(f"- Exit plan: hold up to {c['hold_weeks']} weeks; sell early if it loses {abs(c['stop_loss']):.0%} "
                         f"(coupons included), gets back to par, or is cut to CCC.")
        return "\n".join(lines)

    side = a.get("side")
    size = f"{abs(w) * 100:.1f}% of the stock sleeve" if act in ("BUY", "SHORT", "ADD", "TRIM") else f"was {abs(pw) * 100:.1f}%"
    verb = {"BUY": "BUY", "SHORT": "SHORT", "SELL": "SELL", "COVER": "COVER (buy back)", "ADD": "ADD TO", "TRIM": "TRIM"}[act]
    lines.append(f"**{verb} {t}** ({side}, {size})" + (f", score {a['score']:+.2f}" if a.get("score") is not None else ""))
    if act in ("BUY", "SHORT", "ADD", "TRIM"):
        if act in ("ADD", "TRIM"):
            lines.append(f"- Why the size changed: {a['reason']}.")
        for p in a.get("parts", []):
            sid = p["signal"]
            sc = cfg["signals"].get(sid, {})
            tag = "pushes long" if p["contrib"] > 0 else "pushes short"
            age = f"{p['age_days'] // 7} weeks old" if p.get("age_days", 0) >= 7 else "new this week"
            link = f" ([source]({p['link']}))" if str(p.get("link", "")).startswith("http") else ""
            lines.append(f"- **{labels.get(sid, sid)}** ({tag} {p['contrib']:+.2f}, {age}): {cell(p['detail'], 400)}{link}")
            if act in ("BUY", "SHORT"):
                lines.append(f"  - Why this signal matters: {cell(sc.get('why', ''), 400)}")
                bt = backtest_line(sid, study, sc.get("side"))
                if bt:
                    lines.append(f"  - Track record: {bt}")
        if act in ("BUY", "SHORT"):
            e = cfg["equity"]
            stop = e["stop_loss_long"] if side == "long" else e["stop_loss_short"]
            longest = max((cfg["signals"].get(p["signal"], {}).get("hold_weeks", 13) for p in a.get("parts", [])), default=13)
            lines.append(f"- Exit plan: the signal fades over about {longest} weeks; exit earlier if a stronger name needs "
                         f"the room, or at the stop-loss ({stop:+.0%} from our entry price).")
            lines.append(f"- What would make us wrong: " + wrong_line(a.get("parts", []), side))
    else:
        lines.append(f"- Why: {a['reason']}.")
        res = a.get("result")
        if res is not None and not (isinstance(res, float) and math.isnan(res)):
            spy = a.get("result_spy")
            vs = f" vs the S&P 500 {pct(spy)} over the same days" if spy is not None and not (isinstance(spy, float) and math.isnan(spy)) else ""
            gain = res if side == "long" else -res
            lines.append(f"- Result: stock {pct(res)} since we {'bought' if side == 'long' else 'shorted'} on "
                         f"{str(a.get('entry_date', ''))[:10]}{vs}, so this {side} {'made' if gain > 0 else 'lost'} {pct(abs(gain), False)}.")
    return "\n".join(lines)


def wrong_line(parts, side):
    sigs = {p["signal"] for p in parts}
    if side == "long":
        if "insider_cluster" in sigs:
            return ("insiders sometimes buy to send a signal before bad news, or buy small amounts relative to "
                    "their wealth; check the 10-Q for what they might be reacting to.")
        if sigs & {"activist_13d", "stake_13d"}:
            return "the activist settles for little, or sells out; the stock already jumped on the 13D."
        return "the market is right that the business is shrinking; the next quarter shows it."
    if "analyst_sour" in sigs and not sigs & {"lockup_expiry", "crowded_short", "distress", "accounting_redflag",
                                               "comment_letter", "bonds_falling", "credit_downgrade"}:
        return ("the bad news is already in the price (the stock fell hard on the call), or next quarter proves the "
                "analysts too gloomy. Read the call: are they worried about something new, or repeating an old worry?")
    if "lockup_expiry" in sigs:
        return "the selling is already priced in (well-known date), or insiders keep holding."
    if "crowded_short" in sigs:
        return "a short squeeze: good news forces short sellers to buy back all at once."
    return "the company fixes the problem (refinancing, clean audit, a buyer shows up); shorts lose fast on good news."


def backtest_line(sid, study, side):
    if study is None or study.empty or sid not in set(study["signal"]):
        return "not testable on past data yet; it builds a live record from now on."
    r = study[study["signal"] == sid].iloc[0]
    n = r.get("n_63", 0)
    if not n or n < 10:
        return f"only {int(n or 0)} past events with 3 months of data so far."
    word = "lagged" if side == "short" else "beat"
    v = verdict(r["t_63"], n).replace("*", "")
    return (f"{v}. In the backtest the {int(n)} past cases {word} small caps by {pct(r['edge_63'])} on average over the "
            f"next 3 months (median {pct(r['median_63'])}, right {pct(r['hit_63'], False, 0)} of the time, "
            f"t-stat {num(r['t_63'], 1)}).")


# ---------------------------------------------------------------------------
# the pages
# ---------------------------------------------------------------------------
def book_tables(cfg, live_reb, close, labels):
    if live_reb is None or live_reb.empty:
        return "_No positions yet._\n"
    d = live_reb["date"].max()
    g = live_reb[(live_reb["date"] == d) & (live_reb["ticker"] != "CASH")]
    out = []
    for side in ("long", "short"):
        s = g[g["side"] == side].copy()
        if s.empty:
            out.append(f"**{side.title()}s:** none this week.\n")
            continue
        s["absw"] = s["weight"].abs()
        s = s.sort_values("absw", ascending=False)
        out.append(f"**{side.title()}s** ({s['absw'].sum() * 100:.0f}% of the stock sleeve)\n")
        out.append("| Ticker | Weight | Score | Signals behind it | Held since | Return since entry |")
        out.append("|---|---|---|---|---|---|")
        for r in s.itertuples():
            since = held_since(live_reb, r.ticker, side)
            ret = ""
            if r.ticker in close and since is not None:
                ss = close[r.ticker].dropna()
                a = ss[ss.index >= since]
                if len(a) >= 2:
                    ret = pct(a.iloc[-1] / a.iloc[0] - 1)
            sigs = ", ".join(labels.get(k.split(":")[0], k.split(":")[0]) for k in str(r.signals).split(";") if k)
            out.append(f"| [{r.ticker}](https://finance.yahoo.com/quote/{r.ticker}) | {abs(r.weight) * 100:.1f}% | {r.score:+.2f} | "
                       f"{cell(sigs, 120)} | {since.date() if since is not None else ''} | {ret or 'from next week'} |")
        out.append("")
    return "\n".join(out)


def held_since(reb, ticker, side):
    """First date of the current unbroken run of holding this ticker on this side."""
    dates = sorted(reb["date"].unique())
    held = set(zip(reb["date"], reb["ticker"], reb["side"]))
    since = None
    for d in reversed(dates):
        if (d, ticker, side) in held:
            since = d
        else:
            break
    return pd.Timestamp(since) if since is not None else None


def bonds_table(hold):
    if hold is None or hold.empty:
        return "_No bonds held yet (no candidate passed the rules this week)._\n"
    out = ["| Bond | Strategy | Bought | Price then → now | Return incl. coupons | Rating now |", "|---|---|---|---|---|---|"]
    for r in hold.itertuples():
        days = (pd.Timestamp(r.last_date) - pd.Timestamp(r.entry_date)).days
        tot = (float(r.last_px) + float(r.coupon) * days / 365) / float(r.entry_px) - 1
        tk = f" ({r.ticker})" if isinstance(r.ticker, str) and r.ticker else ""
        out.append(f"| {cell(r.issuer, 40)}{tk} {float(r.coupon):.2f}% '{str(r.maturity)[2:4]} | {r.strategy.replace('_', ' ')} | "
                   f"{r.entry_date} | {float(r.entry_px):.1f} → {float(r.last_px):.1f} | {pct(tot)} | {r.rating} |")
    return "\n".join(out) + "\n"


def study_table(study, sigtab_live, cfg, horizons):
    if study is None or study.empty:
        return "_The backtest has no events yet (the first history download may still be running)._\n"
    lab = {1: "1 wk", 5: "1 wk", 21: "1 mo", 63: "3 mo", 126: "6 mo"}
    hs = [h for h in horizons if f"edge_{h}" in study]
    head = "| Signal | Side | Events | " + " | ".join(f"Edge {lab.get(h, str(h) + 'd')}" for h in hs) + \
           " | 3 mo vs S&P | Right how often (3 mo) | t-stat (3 mo) | Verdict | Live weight |"
    out = [head, "|" + "---|" * (len(hs) + 8)]
    st = study.copy()
    st["_t"] = st.get("t_63", pd.Series(0, index=st.index)).fillna(-99)
    for r in st.sort_values("_t", ascending=False).itertuples():
        sc = cfg["signals"].get(r.signal, {})
        cells = [pct(getattr(r, f"edge_{h}", float("nan"))) for h in hs]
        n63 = getattr(r, "n_63", 0)
        lw = sigtab_live.loc[r.signal, "weight"] if r.signal in sigtab_live.index else float("nan")
        bw = sc.get("weight", 0)
        tilt = f"{lw:.2f}" + (f" (×{lw / bw:.2f})" if bw and abs(lw / bw - 1) > 0.01 else "")
        out.append(f"| {sc.get('label', r.signal)} | {sc.get('side', '?')} | {r.events:,} | " + " | ".join(cells) +
                   f" | {pct(getattr(r, 'spy_edge_63', float('nan')))}" +
                   f" | {pct(getattr(r, 'hit_63', float('nan')), False, 0)} | {num(getattr(r, 't_63', float('nan')), 1)} | "
                   f"{verdict(getattr(r, 't_63', float('nan')), n63)} | {tilt} |")
    return "\n".join(out) + "\n"


def stats_table(rows):
    """rows: [(label, stats dict)]"""
    out = ["| | Total return | Per year | Volatility | Sharpe | Worst drawdown | Beta to S&P | Alpha per year |",
           "|---|---|---|---|---|---|---|---|"]
    for lab, s in rows:
        if not s:
            continue
        out.append(f"| {lab} | {pct(s.get('total'))} | {pct(s.get('cagr'))} | {pct(s.get('vol'), False)} | "
                   f"{num(s.get('sharpe'))} | {pct(s.get('max_dd'))} | {num(s.get('beta'))} | {pct(s.get('alpha'))} |")
    return "\n".join(out) + "\n"


def attribution_table(att, labels):
    if att is None or att.empty:
        return "_Nothing to attribute yet._\n"
    out = ["| Signal | Position-weeks | Different stocks | Profit (% of starting capital) | Profit above small caps | Beat small caps |",
           "|---|---|---|---|---|---|"]
    for r in att.itertuples():
        out.append(f"| {labels.get(r.signal, r.signal)} | {r.positions:,} | {r.names:,} | {r.contrib_pct:+.1f} | "
                   f"{r.xs_pct:+.1f} | {pct(r.win_rate, False, 0)} |")
    return "\n".join(out) + "\n"


def write_all(ctx):
    """ctx: dict with everything fund.py computed. Writes LATEST.md, TRADES.md, the HTML page."""
    cfg = ctx["cfg"]
    run = ctx["run_date"]
    labels = {k: v.get("label", k) for k, v in cfg["signals"].items()}
    L = [f"# Paper hedge fund: {run}", ""]
    L.append(f"**{cfg['name']}**: a pretend ${cfg['inception_nav'] / 1e6:.0f}M fund that trades ONLY on what this repo's "
             f"free trackers find. Stocks ({cfg['sleeves']['equity']:.0%} of capital, long/short) and corporate bonds "
             f"({cfg['sleeves']['credit']:.0%}). No real money. Every trade below says why. Guide: `FUND.md`.")
    L.append("")
    # --- scoreboard
    L.append("## Scoreboard")
    L.append("")
    lv = ctx.get("live_perf") or {}
    if lv.get("points", 0) >= 2:
        L.append(f"Live since **{lv['inception']}** ({lv['weeks']} weeks).")
        L.append("")
        L.append("| | Fund | Stock sleeve | Bond sleeve | S&P 500 (SPY) | High-yield bonds (HYG) | 80/20 SPY/HYG |")
        L.append("|---|---|---|---|---|---|---|")
        for lab, key in (("This week", "wk"), ("Since inception", "total")):
            L.append(f"| {lab} | {pct(lv.get('fund_' + key))} | {pct(lv.get('eq_' + key))} | {pct(lv.get('cr_' + key))} | "
                     f"{pct(lv.get('spy_' + key))} | {pct(lv.get('hyg_' + key))} | {pct(lv.get('blend_' + key))} |")
        L.append("")
        L.append(f"Fund value: **${lv.get('fund_value', 0):,.0f}** (started at ${cfg['inception_nav']:,.0f}). "
                 f"Stock sleeve exposure: {lv.get('long_gross', 0):.0%} long, {lv.get('short_gross', 0):.0%} short "
                 f"(net {lv.get('long_gross', 0) - lv.get('short_gross', 0):+.0%}). Bonds held: {lv.get('bonds', 0)}.")
        if ctx.get("live_png"):
            L.append("")
            L.append("![Live performance](performance.png)")
    else:
        L.append(f"Live record starts **{lv.get('inception', run)}**. Trades below are placed at today's close; "
                 f"the first returns show up next Monday. Until then, the backtest further down shows how the same "
                 f"rules would have done since {cfg['backtest']['start'][:4]}.")
    L.append("")
    # --- trades
    acts = ctx.get("actions_today") or []
    L.append(f"## This week's trades ({len(acts)})")
    L.append("")
    if not acts:
        L.append("_No changes this week: the book is unchanged._")
    order = {"SELL": 0, "COVER": 0, "BUY": 1, "SHORT": 1, "ADD": 2, "TRIM": 2}
    for a in sorted(acts, key=lambda a: (a.get("sleeve", "equity") == "credit", order.get(a["action"], 3), -abs(a.get("weight") or a.get("prev_weight") or 0))):
        L.append(explain(a, cfg, ctx.get("study"), labels))
        L.append("")
    # --- book
    L.append("## What the fund holds now")
    L.append("")
    L.append("### Stocks")
    L.append("")
    L.append(book_tables(cfg, ctx.get("live_reb"), ctx.get("close", pd.DataFrame()), labels))
    L.append("### Bonds")
    L.append("")
    L.append(bonds_table(ctx.get("credit_hold")))
    # --- which signals work
    b = ctx.get("bt_perf") or {}
    L.append(f"## Which signals actually work? (backtest {cfg['backtest']['start'][:4]} to now)")
    L.append("")
    L.append("**Edge** = how much the stock beat **small caps (IWM, the Russell 2000)** after the signal, on average "
             "(for SHORT signals, how much it LAGGED, so + always means the signal was right). Why small caps and not the "
             "S&P: these signals fire mostly on small and mid caps, and 2023-26 was a mega-cap market, so 'lagged the S&P' "
             "mostly means 'wasn't big tech'. The 'vs S&P' column shows that version for comparison. Entry is the close of "
             "the trading day after the filing. t-stat above 2 means the result is unlikely to be luck. **Live weight** = "
             "the weight the live fund uses now: the fund.yaml weight, scaled up for signals that worked and down for ones "
             "that didn't.")
    L.append("")
    L.append(study_table(ctx.get("study"), ctx["sigtab_live"], cfg, cfg["backtest"]["horizons"]))
    if b:
        L.append("**The whole strategy, simulated** (same rules as the live fund, weekly rebalancing, with trading and "
                 "borrow costs, fixed fund.yaml weights so no hindsight):")
        L.append("")
        ex = ctx.get("bt_extra") or {}
        L.append(stats_table([("Simulated stock sleeve", b), ("  of which: long book alone (100% long)", ex.get("bt_long") or {}),
                              ("  of which: short book alone (50% short, rest cash)", ex.get("bt_short") or {}),
                              ("S&P 500 (SPY)", ctx.get("bt_spy") or {}), ("Small caps (IWM)", ctx.get("bt_iwm") or {})]))
        yr = ex.get("yearly")
        if yr is not None and len(yr):
            L.append("| Year | Simulated fund | S&P 500 | Small caps |")
            L.append("|---|---|---|---|")
            for d, r in yr.iterrows():
                L.append(f"| {d.year} | {pct(r['Fund (sim)'])} | {pct(r['SPY'])} | {pct(r['IWM'])} |")
            L.append("")
        L.append("**Read this like a skeptical PM:** a backtest this good is an UPPER bound. Reasons it's too rosy: "
                 "(1) survivorship: companies that went bust and delisted mostly vanish from Yahoo, which flatters the "
                 "long book (insider buys at later-bankrupt companies drop out) while hiding some short winners; "
                 "(2) shorting tiny distressed stocks is often impossible or costs far more than the 20% a year assumed; "
                 "(3) free price data on small stocks has errors; (4) the SEC-letter history uses a crude rule that also "
                 "catches companies raising money (S-1 reviews), so part of that 'edge' is really 'dilutive issuers lag'. "
                 "The live record from today onward is the real test.")
        L.append("")
        if ctx.get("bt_png"):
            L.append("![Backtest](backtest.png)")
            L.append("")
        for key, title in (("winners", "Biggest winners in the simulation"), ("losers", "Biggest losers in the simulation")):
            t = ex.get(key)
            if t is None or not len(t):
                continue
            L.append(f"**{title}** (check these by hand: one huge winner can carry a backtest, and a bad price on a tiny "
                     f"stock can fake one):")
            L.append("")
            L.append("| Ticker | Side | Weeks held | First held | Profit (% of starting capital) | Best week | Worst week | Signals |")
            L.append("|---|---|---|---|---|---|---|---|")
            for r in t.itertuples():
                want = 1 if r.side == "long" else -1
                sigs = ", ".join(labels.get(k.split(":")[0], k.split(":")[0]) for k in str(r.signals).split(";")
                                 if k and ":" in k and (float(k.split(":")[1]) > 0) == (want > 0))
                L.append(f"| {r.ticker} | {r.side} | {r.weeks} | {str(r.first)[:10]} | {r.contrib * 100:+.1f} | "
                         f"{pct(r.best_week)} | {pct(r.worst_week)} | {cell(sigs, 80)} |")
            L.append("")
        L.append("Where the simulated profit came from. 'Profit' includes riding the market up (the fund is net long), "
                 "so the fairer column is 'profit above small caps': what each signal added beyond just owning stocks.")
        L.append("")
        L.append(attribution_table(ctx.get("bt_att"), labels))
    nb = [labels[k] for k, v in cfg["signals"].items() if not v.get("backtest")]
    if nb:
        L.append(f"Not testable on past data (live record only): {', '.join(nb)}. The bond sleeve is live-only too "
                 f"(no free bond price history).")
        L.append("")
    if ctx.get("live_att") is not None and len(ctx["live_att"]):
        L.append("**Live attribution** (real paper trades since inception):")
        L.append("")
        L.append(attribution_table(ctx["live_att"], labels))
    L.append("**Other caveats:** text search can catch boilerplate; lock-ups are assumed to be 180 days; the SEC-letter "
             "backtest uses a simpler rule (2nd letter within a year) than the live tracker.")
    L.append("")
    # --- health
    L.append("## Run health")
    L.append("")
    L.append("| Step | Status | Note |")
    L.append("|---|---|---|")
    for s, st, note in ctx.get("status", []):
        L.append(f"| {s} | {st} | {cell(note, 160)} |")
    L.append("")
    text = "\n".join(L)
    os.makedirs(os.path.join(OUT, "reports"), exist_ok=True)
    with open(os.path.join(OUT, "LATEST.md"), "w") as f:
        f.write(text)
    with open(os.path.join(OUT, "reports", f"{run}.md"), "w") as f:
        f.write(text)
    write_journal(ctx, labels)
    write_html(text, ctx)
    return text


def write_journal(ctx, labels):
    """TRADES.md: every live trade ever, newest first, with its reason."""
    cfg = ctx["cfg"]
    allacts = ctx.get("journal") or []
    L = ["# Trade journal", "",
         "Every paper trade the fund has made, newest first, with the reason at the time. Spreadsheet: `trades.csv`.", ""]
    by_date = {}
    for a in allacts:
        by_date.setdefault(str(a["date"])[:10], []).append(a)
    for d in sorted(by_date, reverse=True):
        L.append(f"## {d}")
        L.append("")
        for a in by_date[d]:
            L.append(explain(a, cfg, ctx.get("study"), labels))
            L.append("")
    with open(os.path.join(OUT, "TRADES.md"), "w") as f:
        f.write("\n".join(L))


def write_html(md_text, ctx):
    """A single self-contained web page (charts embedded), for GitHub Pages or to open locally."""
    import html as H
    body = []
    in_table = False
    for line in md_text.split("\n"):
        if line.startswith("|"):
            cells = [c.strip() for c in line.strip("|").split("|")]
            if all(set(c) <= set("-: ") for c in cells):
                continue
            if not in_table:
                body.append("<table>")
                in_table = True
                body.append("<tr>" + "".join(f"<th>{inline(c)}</th>" for c in cells) + "</tr>")
            else:
                body.append("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in cells) + "</tr>")
            continue
        if in_table:
            body.append("</table>")
            in_table = False
        if line.startswith("!["):
            name = line[line.find("(") + 1:line.find(")")]
            p = os.path.join(OUT, name)
            if os.path.exists(p):
                b64 = base64.b64encode(open(p, "rb").read()).decode()
                body.append(f'<img src="data:image/png;base64,{b64}" style="max-width:100%">')
        elif line.startswith("### "):
            body.append(f"<h3>{inline(line[4:])}</h3>")
        elif line.startswith("## "):
            body.append(f"<h2>{inline(line[3:])}</h2>")
        elif line.startswith("# "):
            body.append(f"<h1>{inline(line[2:])}</h1>")
        elif line.startswith("  - "):
            body.append(f"<div class='sub'>{inline(line[4:])}</div>")
        elif line.startswith("- "):
            body.append(f"<div class='li'>{inline(line[2:])}</div>")
        elif line.strip():
            body.append(f"<p>{inline(line)}</p>")
    if in_table:
        body.append("</table>")
    css = ("body{font-family:-apple-system,Segoe UI,Helvetica,Arial,sans-serif;max-width:1100px;margin:30px auto;padding:0 20px;"
           "color:#222;line-height:1.45}h1{color:#00274C}h2{color:#00274C;border-bottom:2px solid #FFCB05;padding-bottom:4px;margin-top:34px}"
           "table{border-collapse:collapse;margin:10px 0;font-size:13px}th{background:#00274C;color:#fff;text-align:left}"
           "td,th{border:1px solid #ddd;padding:5px 8px}tr:nth-child(even) td{background:#f7f7f7}.li{margin:3px 0 3px 18px}"
           ".sub{margin:2px 0 2px 40px;color:#555;font-size:14px}a{color:#00274C}")
    page = f"<!DOCTYPE html><html><head><meta charset='utf-8'><title>{H.escape(ctx['cfg']['name'])}</title><style>{css}</style></head><body>{''.join(body)}</body></html>"
    os.makedirs(os.path.join(ROOT, "docs"), exist_ok=True)
    with open(os.path.join(ROOT, "docs", "index.html"), "w") as f:
        f.write(page)


def inline(s):
    import html as H
    import re
    s = H.escape(s)
    s = re.sub(r"\*\*(.+?)\*\*", r"<b>\1</b>", s)
    s = re.sub(r"\[([^\]]+)\]\((https?://[^)]+)\)", r"<a href='\2'>\1</a>", s)
    s = re.sub(r"`([^`]+)`", r"<code>\1</code>", s)
    s = re.sub(r"(?<![\w*])_([^_]+)_(?![\w*])", r"<i>\1</i>", s)
    return s
