"""
macro.py: the weekly macro + market dashboard (the "how's the market?" numbers).

WHAT IT DOES, in plain words
    1. Pulls ~35 market and economy numbers from free sources that need no keys:
         - FRED (the St. Louis Fed's free data site): Treasury yields, the yield curve, credit
           spreads (investment grade, junk, CCC), CPI, jobs, retail sales, bank lending standards
         - Yahoo Finance (through the yfinance library): S&P 500, Nasdaq, small caps, VIX, oil,
           gold, copper, the dollar, sector ETFs, and fed funds futures (what the market expects
           the Fed to do)
         - The SEC's free full-text search: how many companies reported a bankruptcy each week
         - The Fed / BLS / BEA websites: dates of the next Fed meeting and big data releases
    2. For each number it works out the change since last week, where it sits vs the last
       5 years (a "percentile": 90th = higher than 90% of the last 5 years), and picks a plain-
       English line on why the move matters.
    3. It runs "cross-checks" that compare numbers with each other (stocks vs credit, big stocks
       vs the average stock, copper vs gold vs yields, layoffs vs unemployment...), because the
       interesting signal is usually where two markets disagree.
    4. It writes a 30-second "walk me through the markets" script for interviews.

OUTPUT (all in data/macro/)
    LATEST.md      read this (it also goes into the Monday digest email)
    reports/       every past week's report
    history.csv    every number on every run (open in Excel)
    run_log.csv    which sources worked or failed each run

Free: GitHub runs it every Monday (.github/workflows/macro.yml). No Claude credits, no keys.
To change WHICH numbers it tracks, edit macro.yaml. To run it yourself:
    python macro.py
    python examples/test_macro.py      (offline self-test with made-up data, no internet)
"""
import argparse
import datetime as dt
import io
import os
import re
import sys
import traceback

import numpy as np
import pandas as pd
import yaml

ROOT = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(ROOT, "data", "macro")
RUN = dt.date.today()
LOG = []           # (source, item, status, detail) for run_log.csv


def log(source, item, ok, detail=""):
    LOG.append({"run_date": RUN.isoformat(), "source": source, "item": item,
                "status": "PASS" if ok else "FAIL", "detail": str(detail)[:200]})
    if not ok:
        print(f"  FAILED {source} {item}: {detail}", file=sys.stderr)


def load_cfg():
    with open(os.path.join(ROOT, "macro.yaml")) as f:
        return yaml.safe_load(f)


# ---------------------------------------------------------------------------
# 1. Downloading
# ---------------------------------------------------------------------------
def _get(url, params=None, timeout=40):
    from altdata.common import get
    return get(url, params=params, timeout=timeout)


def fetch_fred(code, start):
    """One FRED series -> (pandas Series, source name). If FRED refuses, altdata/fred.py asks the
    agency that publishes the number (Treasury, NY Fed, BLS...) instead."""
    from altdata import fred
    return fred.get(code, start)


def fetch_yf(codes, period="6y"):
    """Daily closing prices for many Yahoo tickers at once -> DataFrame (date x ticker)."""
    import yfinance as yf
    data = yf.download(list(codes), period=period, interval="1d", auto_adjust=False,
                       progress=False, threads=True, group_by="column")
    close = data["Close"] if isinstance(data.columns, pd.MultiIndex) else data[["Close"]].rename(columns={"Close": codes[0]})
    close.index = pd.to_datetime(close.index).tz_localize(None)
    return close


# ---------------------------------------------------------------------------
# 2. Turning a raw series into "the number", "the change", "the percentile"
# ---------------------------------------------------------------------------
def frequency(s):
    """'daily', 'weekly', 'monthly' or 'quarterly', from the typical gap between data points."""
    if len(s) < 3:
        return "daily"
    gap = pd.Series(s.index[-12:]).diff().dt.days.median()
    if gap <= 4:
        return "daily"
    if gap <= 10:
        return "weekly"
    if gap <= 45:
        return "monthly"
    return "quarterly"


def transform(s, unit):
    """CPI-style indexes become % change vs a year ago; payrolls become the monthly change."""
    if unit == "yoy":
        per_year = 12 if frequency(s) == "monthly" else 4
        return (s / s.shift(per_year) - 1).dropna() * 100
    if unit == "diff":
        return s.diff().dropna()
    if unit == "k":
        return s / 1000.0
    return s


def value_on_or_before(s, when):
    sub = s[s.index <= pd.Timestamp(when)]
    return (sub.index[-1], sub.iloc[-1]) if len(sub) else (None, None)


def change_in_units(unit, new, old):
    """The change, in the units people quote: bp for rates/spreads, % for prices, points otherwise."""
    if new is None or old is None or pd.isna(new) or pd.isna(old):
        return None
    if unit in ("pct", "bp"):
        return (new - old) * 100            # percent -> basis points
    if unit == "level":
        return (new / old - 1) * 100 if old else None
    return new - old                         # yoy / pts: points; diff / k: thousands


def percentile(s, years, value):
    hist = s[s.index >= s.index[-1] - pd.Timedelta(days=365 * years)]
    if len(hist) < 8:
        return None
    return float((hist < value).mean() * 100)


def describe(item, raw, lookback_years):
    """All the facts about one number, as a dict."""
    unit = item["unit"]
    s = transform(raw, unit)
    if s.empty:
        raise ValueError("not enough data")
    freq = frequency(raw)
    last_date, last = s.index[-1], float(s.iloc[-1])
    if freq in ("daily", "weekly"):
        prev_date, prev = value_on_or_before(s, last_date - pd.Timedelta(days=7))
        compare = "1w"
    else:
        prev_date, prev = (s.index[-2], float(s.iloc[-2])) if len(s) > 1 else (None, None)
        compare = "prior release"
    _, m_ago = value_on_or_before(s, last_date - pd.Timedelta(days=30 if freq != "quarterly" else 91))
    chg = change_in_units(unit, last, prev)
    return {
        "id": item["id"], "label": item["label"], "group": item.get("group", "Other"), "unit": unit,
        "freq": freq, "obs_date": last_date.date(), "value": last, "prev": prev,
        "chg": chg, "compare": compare,
        "chg_1m": change_in_units(unit, last, m_ago) if freq in ("daily", "weekly") else None,
        "pctile": percentile(s, lookback_years, last),
        "notable": chg is not None and abs(chg) >= float(item.get("notable", 1e9)),
        "line": (item.get("up") if (chg or 0) > 0 else item.get("down")) or "",
        "series": s,
    }


# ---------------------------------------------------------------------------
# 3. Formatting numbers for humans
# ---------------------------------------------------------------------------
def fmt_value(unit, v):
    if v is None or pd.isna(v):
        return "n/a"
    if unit == "pct":
        return f"{v:.2f}%"
    if unit == "pts":
        return f"{v:.2f}%" if abs(v) < 10 else f"{v:.1f}%"
    if unit == "bp":
        return f"{v * 100:.0f} bp"
    if unit == "yoy":
        return f"{v:.1f}%"
    if unit == "diff":
        return f"{v:+,.0f}k"
    if unit == "k":
        return f"{v:,.0f}k"
    return f"{v:,.2f}" if abs(v) < 1000 else f"{v:,.0f}"


def fmt_change(unit, c):
    if c is None or pd.isna(c):
        return "n/a"
    if abs(c) < 0.005 or (unit in ("pct", "bp") and abs(c) < 0.5):
        return "unch."
    if unit in ("pct", "bp"):
        return f"{c:+.0f} bp"
    if unit == "level":
        return f"{c:+.1f}%"
    if unit in ("diff", "k"):
        return f"{c:+,.0f}k"
    return f"{c:+.1f} pt" if abs(c) >= 0.1 else f"{c:+.2f} pt"


def fmt_pctile(p):
    if p is None:
        return "n/a"
    p = int(round(p))
    suffix = "th" if 10 <= p % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(p % 10, "th")
    return f"{p}{suffix}"


def arrow(c):
    if c is None or pd.isna(c) or abs(c) < 1e-9:
        return "flat"
    return "rose" if c > 0 else "fell"


# ---------------------------------------------------------------------------
# 4. Sector table, fed funds futures, bankruptcies, calendar
# ---------------------------------------------------------------------------
def returns_table(close, names):
    """Week, month and year-to-date % returns for each ticker in names, best week first."""
    rows = []
    for t, name in names.items():
        if t not in close.columns:
            continue
        s = close[t].dropna()
        if len(s) < 30:
            continue
        last_d, last = s.index[-1], s.iloc[-1]
        _, w = value_on_or_before(s, last_d - pd.Timedelta(days=7))
        _, m = value_on_or_before(s, last_d - pd.Timedelta(days=30))
        _, y = value_on_or_before(s, pd.Timestamp(last_d.year - 1, 12, 31))
        rows.append({"ticker": t, "name": name, "1w": (last / w - 1) * 100 if w else None,
                     "1m": (last / m - 1) * 100 if m else None, "ytd": (last / y - 1) * 100 if y else None})
    return pd.DataFrame(rows).sort_values("1w", ascending=False) if rows else pd.DataFrame()


MONTH_CODES = "FGHJKMNQUVXZ"


def fed_futures_tickers(n, start=None):
    """Yahoo tickers for the next n monthly 30-day fed funds futures, e.g. ZQF27.CBT = Jan 2027."""
    start = start or RUN
    out = []
    y, m = (start.year + 1, 1) if start.month == 12 else (start.year, start.month + 1)   # skip this month (partly over)
    for _ in range(n):
        out.append((dt.date(y, m, 1), f"ZQ{MONTH_CODES[m - 1]}{str(y)[2:]}.CBT"))
        m += 1
        if m == 13:
            y, m = y + 1, 1
    return out


def fed_path(close, months, effr):
    """Expected fed funds rate for each coming month (100 - futures price), and its weekly change."""
    rows = []
    for month, t in months:
        if t not in close.columns:
            continue
        s = close[t].dropna()
        if s.empty:
            continue
        implied = 100 - float(s.iloc[-1])
        _, wk = value_on_or_before(s, s.index[-1] - pd.Timedelta(days=7))
        rows.append({"month": month, "ticker": t, "implied": implied,
                     "vs_now_bp": (implied - effr) * 100 if effr is not None else None,
                     "chg_1w_bp": (implied - (100 - wk)) * 100 if wk is not None else None})
    return pd.DataFrame(rows)


def bankruptcy_counts(weeks=13):
    """How many SEC-reporting companies filed an 8-K under Item 1.03 (Bankruptcy) each week."""
    from distress import search
    end = RUN
    rows = []
    for i in range(weeks):
        wk_end = end - dt.timedelta(days=7 * i)
        wk_start = wk_end - dt.timedelta(days=6)
        hits, _ = search('"Bankruptcy or Receivership"', "8-K", wk_start.isoformat(), wk_end.isoformat(), max_hits=300)
        hits = hits[hits["items"].astype(str).str.contains(r"1\.03")] if len(hits) else hits
        rows.append({"week_ending": wk_end, "companies": int(hits["cik"].nunique()) if len(hits) else 0,
                     "names": ", ".join(sorted(hits["company"].unique())[:6]) if len(hits) else ""})
    return pd.DataFrame(rows).sort_values("week_ending")


def fomc_dates():
    """Upcoming FOMC (Fed rate decision) meeting end dates, scraped from federalreserve.gov."""
    from bs4 import BeautifulSoup
    html = _get("https://www.federalreserve.gov/monetarypolicy/fomccalendars.htm").text
    soup = BeautifulSoup(html, "html.parser")
    months = {m: i + 1 for i, m in enumerate(["January", "February", "March", "April", "May", "June", "July",
                                               "August", "September", "October", "November", "December"])}
    out = []
    for panel in soup.select("div.panel"):
        head = panel.find(["h4", "h5"])
        ym = re.search(r"(20\d\d) FOMC Meetings", head.get_text() if head else "")
        if not ym:
            continue
        year = int(ym.group(1))
        for row in panel.select("div.fomc-meeting"):
            mon = row.select_one(".fomc-meeting__month")
            day = row.select_one(".fomc-meeting__date")
            if not mon or not day:
                continue
            mon_txt = mon.get_text(" ", strip=True).split("/")[-1].strip()
            dnum = re.findall(r"\d+", day.get_text())
            if mon_txt not in months or not dnum:
                continue
            try:
                d = dt.date(year, months[mon_txt], int(dnum[-1]))
            except ValueError:
                continue
            sep = "*" in day.get_text()
            out.append({"date": d, "event": "FOMC rate decision" + (" + new dot plot (SEP)" if sep else ""),
                        "source": "Federal Reserve"})
    return [e for e in out if e["date"] >= RUN]


def ics_events(url, source, keep):
    """Events from a public .ics calendar file (BLS and BEA publish their release schedules this way)."""
    text = _get(url).text.replace("\r\n ", "").replace("\n ", "")
    out = []
    for block in text.split("BEGIN:VEVENT")[1:]:
        summ = re.search(r"\nSUMMARY[^:]*:(.+)", block)
        start = re.search(r"\nDTSTART[^:]*:(\d{8})(T(\d{4}))?", block)
        if not summ or not start:
            continue
        name = summ.group(1).strip().replace("\\,", ",")
        if keep and not any(k.lower() in name.lower() for k in keep):
            continue
        d = dt.datetime.strptime(start.group(1), "%Y%m%d").date()
        t = start.group(3)
        out.append({"date": d, "event": name + (f" ({int(t[:2]) % 12 or 12}:{t[2:]} {'AM' if int(t[:2]) < 12 else 'PM'} ET)" if t else ""),
                    "source": source})
    return out


# ---------------------------------------------------------------------------
# 5. Cross-checks: where two numbers disagree (the interesting part)
# ---------------------------------------------------------------------------
def sahm(unrate):
    """Sahm rule: 3-month average unemployment minus its lowest 3-month average in the prior 12 months."""
    avg3 = unrate.rolling(3).mean().dropna()
    if len(avg3) < 13:
        return None
    return float(avg3.iloc[-1] - avg3.iloc[-13:-1].min())


def cross_checks(d, sectors, bk, spy_pe=None):
    """Plain-English signals from comparing numbers with each other. Returns a list of strings."""
    out = []
    g = lambda k, f="chg": d[k][f] if k in d and d[k].get(f) is not None else None   # noqa: E731

    # Stocks vs credit: credit usually moves first, so a disagreement is worth a look.
    spx, hy = g("spx"), g("hy_oas")
    if spx is not None and hy is not None:
        if spx > 0.5 and hy > 8:
            out.append(f"**Stocks and credit disagree.** The S&P rose {spx:+.1f}% but junk spreads widened {hy:+.0f} bp. "
                       "Bond investors usually spot trouble first, so treat the stock rally with suspicion.")
        elif spx < -0.5 and hy < -8:
            out.append(f"**Credit is calmer than stocks.** The S&P fell {spx:.1f}% but junk spreads tightened {hy:.0f} bp. "
                       "Credit isn't confirming the sell-off, which often means the equity drop is sentiment, not fundamentals.")
        else:
            out.append(f"Stocks ({spx:+.1f}%) and junk spreads ({hy:+.0f} bp) moved in a consistent direction this week: no divergence.")

    # Breadth: S&P (cap-weighted) vs equal-weight. A gap means a few giants are carrying the index.
    if "spx" in d and "rsp" in d and d["spx"].get("chg_1m") is not None and d["rsp"].get("chg_1m") is not None:
        gap = d["spx"]["chg_1m"] - d["rsp"]["chg_1m"]
        if gap > 2:
            out.append(f"**Narrow market.** Over the last month the S&P beat the equal-weight S&P by {gap:.1f} points: a handful of "
                       "mega-caps are doing the work. Good context for a 'the average stock is cheap' long or an 'index concentration' risk slide.")
        elif gap < -2:
            out.append(f"**Broadening market.** The equal-weight S&P beat the regular S&P by {-gap:.1f} points over the month: "
                       "the average stock is catching up to the giants.")
        else:
            out.append(f"Breadth is normal: the S&P and the equal-weight S&P are within {abs(gap):.1f} points over the month.")

    # Yield curve status.
    if "curve_10_3m" in d:
        c = d["curve_10_3m"]["value"]
        ser = d["curve_10_3m"]["series"]
        neg = ser[ser < 0]
        if c < 0:
            out.append(f"**Yield curve inverted** (10y minus 3m = {c * 100:.0f} bp). Every US recession since the 1960s followed an "
                       "inversion, though the lag is long and variable (6 to 24 months).")
        elif len(neg) and (ser.index[-1] - neg.index[-1]).days < 365:
            out.append(f"**Curve recently un-inverted** (now {c * 100:+.0f} bp; last negative {neg.index[-1].date()}). Historically the "
                       "recession tends to arrive AFTER the curve turns positive again, not during the inversion.")
        else:
            out.append(f"Yield curve is positively sloped (10y minus 3m = {c * 100:+.0f} bp): normal shape, no recession signal from rates.")

    # Sahm rule.
    if "unrate" in d:
        s = sahm(d["unrate"]["series"])
        if s is not None:
            state = ("TRIGGERED (0.50+): historically this has meant a recession has started" if s >= 0.5
                     else "getting close (0.30+): watch the next jobs report" if s >= 0.3 else "not close to the 0.50 recession line")
            out.append(f"Sahm rule reading: {s:.2f} pt, {state}.")

    # Claims vs unemployment: claims move weekly, unemployment monthly.
    if "claims" in d and "unrate" in d and d["claims"].get("chg_1m") is not None:
        cm = d["claims"]["chg_1m"]
        if cm > 20:
            out.append(f"**Layoffs picking up:** jobless claims are up {cm:+.0f}k over the month. Claims lead the unemployment rate, "
                       "so the next jobs report could be weaker than consensus.")

    # Copper/gold ratio vs the 10-year (the "Dr. Copper" growth signal).
    if all(k in d for k in ("copper", "gold", "t10y")) and all(d[k].get("chg_1m") is not None for k in ("copper", "gold", "t10y")):
        cg = d["copper"]["chg_1m"] - d["gold"]["chg_1m"]
        ty = d["t10y"]["chg_1m"]
        if cg < -3 and ty > 10:
            out.append(f"**Growth signals disagree.** Copper lagged gold by {-cg:.1f} points this month (metals say growth is slowing) "
                       f"but the 10-year rose {ty:+.0f} bp (bonds say growth/inflation is fine). One of them is wrong.")
        elif cg > 3 and ty < -10:
            out.append(f"**Growth signals disagree.** Copper beat gold by {cg:.1f} points this month (metals see stronger growth) "
                       f"but the 10-year fell {ty:.0f} bp (bonds see weaker growth).")

    # Gold vs real yields: normally they move opposite.
    if all(k in d for k in ("gold", "real10")) and d["gold"].get("chg_1m") is not None and d["real10"].get("chg_1m") is not None:
        gm, rm = d["gold"]["chg_1m"], d["real10"]["chg_1m"]
        if gm > 3 and rm > 10:
            out.append(f"**Gold is ignoring real yields** (gold {gm:+.1f}% and real yields {rm:+.0f} bp over the month; they usually move "
                       "opposite). That points to fear or central-bank buying rather than rates driving gold.")

    # Credit complacency: tight spreads while bankruptcies rise.
    if "hy_oas" in d and bk is not None and len(bk) >= 8:
        recent, before = bk["companies"].tail(4).mean(), bk["companies"].iloc[:-4].mean()
        p = d["hy_oas"].get("pctile")
        if p is not None and p < 30 and before and recent > before * 1.3:
            out.append(f"**Possible credit complacency.** Junk spreads are low (only {fmt_pctile(p)} percentile of 5 years) but bankruptcy "
                       f"8-Ks are running {recent:.1f}/week vs {before:.1f}/week before. Defaults rising while spreads stay tight "
                       "is a classic setup for a restructuring-case thesis.")
        else:
            out.append(f"Bankruptcy 8-Ks: {recent:.1f}/week over the last 4 weeks vs {before:.1f}/week in the 9 weeks before; "
                       f"junk spreads at the {fmt_pctile(p)} percentile of 5 years.")

    # Equity risk premium (rough): S&P earnings yield minus the 10-year real yield.
    if spy_pe and "real10" in d:
        erp = 100 / spy_pe - d["real10"]["value"]
        out.append(f"Rough equity risk premium: S&P earnings yield {100 / spy_pe:.2f}% (P/E {spy_pe:.1f}x trailing) minus 10-year real "
                   f"yield {d['real10']['value']:.2f}% = **{erp:.2f}%**. Below ~2% means stocks pay little extra for their risk vs TIPS.")

    # Sector leadership.
    if sectors is not None and len(sectors):
        top, bot = sectors.iloc[0], sectors.iloc[-1]
        out.append(f"Best sector this week: {top['name']} ({top['1w']:+.1f}%); worst: {bot['name']} ({bot['1w']:+.1f}%).")
    return out


# ---------------------------------------------------------------------------
# 6. The report
# ---------------------------------------------------------------------------
def rundown(d, fed, sectors):
    """A 30-second answer to 'walk me through what's going on in the markets'."""
    parts = []
    if "spx" in d:
        parts.append(f"The S&P 500 is at {fmt_value('level', d['spx']['value'])}, {fmt_change('level', d['spx']['chg'])} on the week")
    if "t10y" in d:
        parts.append(f"the 10-year Treasury is at {d['t10y']['value']:.2f}% ({fmt_change('pct', d['t10y']['chg'])})")
    if "ffr" in d:
        s = f"fed funds is {d['ffr']['value']:.2f}%"
        if fed is not None and len(fed):
            last = fed.iloc[-1]
            moves = last["vs_now_bp"] / 25
            if abs(moves) >= 0.3:
                s += (f", and futures price about {abs(moves):.1f} {'cut' if moves < 0 else 'hike'}{'s' if abs(moves) >= 1.5 else ''} "
                      f"by {last['month'].strftime('%B %Y')}")
            else:
                s += f", with futures pricing no change through {last['month'].strftime('%B %Y')}"
        parts.append(s)
    if "core_pce" in d:
        parts.append(f"core PCE inflation is {d['core_pce']['value']:.1f}% vs the Fed's 2% target")
    if "unrate" in d:
        parts.append(f"unemployment is {d['unrate']['value']:.1f}%")
    if "hy_oas" in d:
        parts.append(f"junk spreads are {d['hy_oas']['value'] * 100:.0f} bp ({fmt_pctile(d['hy_oas']['pctile'])} percentile of 5 years, "
                     f"so credit is {'tight / relaxed' if (d['hy_oas']['pctile'] or 50) < 35 else 'wide / stressed' if (d['hy_oas']['pctile'] or 50) > 70 else 'middling'})")
    if "wti" in d:
        parts.append(f"oil is ${d['wti']['value']:.0f}")
    if "vix" in d:
        parts.append(f"and the VIX is {d['vix']['value']:.1f}")
    if not parts:
        return ""
    txt = ", ".join(parts) + "."
    return txt[0].upper() + txt[1:]


CAL_DAYS = 14
GROUP_ORDER = ["Rates", "Credit", "Stocks", "Commodities & FX", "Economy"]


def table(rows):
    monthly = any(r["compare"] != "1w" for r in rows)
    head = "| Number | Latest | Change | 1 month | 5-yr percentile | As of |\n|---|---|---|---|---|---|"
    lines = [head]
    for r in rows:
        chg = fmt_change(r["unit"], r["chg"])
        if r["compare"] != "1w":
            chg += f" vs prior ({fmt_value(r['unit'], r['prev'])})"
        if r.get("new"):
            chg = "**NEW** " + chg
        lines.append(f"| {r['label']} | {fmt_value(r['unit'], r['value'])} | {chg} | "
                     f"{fmt_change(r['unit'], r['chg_1m']) if r['chg_1m'] is not None else ''} | {fmt_pctile(r['pctile'])} | {r['obs_date']} |")
    note = "_Change = vs one week earlier for daily/weekly numbers; vs the previous release for monthly/quarterly ones._" if monthly else ""
    return "\n".join(lines) + ("\n\n" + note if note else "")


def build_report(d, sectors, fed, bk, cal, checks, failures):
    L = [f"# Macro and market dashboard: {RUN.isoformat()}", ""]
    L.append("Rates, credit spreads, stocks, commodities and the economy, with the change since last week, where each sits vs "
             "the last 5 years, and what it means. Free sources (FRED, Yahoo Finance, SEC, Fed/BLS/BEA). "
             "Percentile: 90th = higher than 90% of the last 5 years.")
    L.append("")

    movers = [r for r in d.values() if r["notable"] and (r["compare"] == "1w" or r.get("new"))]
    movers.sort(key=lambda r: GROUP_ORDER.index(r["group"]) if r["group"] in GROUP_ORDER else 99)
    L.append("## What moved this week (and why it matters)")
    L.append("")
    if movers:
        for r in movers:
            L.append(f"- **{r['label']} {arrow(r['chg'])} {fmt_change(r['unit'], r['chg']).lstrip('+-')}** to "
                     f"{fmt_value(r['unit'], r['value'])} ({fmt_pctile(r['pctile'])} pctile). {r['line']}")
    else:
        L.append("- Quiet week: nothing moved more than its 'notable' threshold in macro.yaml.")
    new = [r for r in d.values() if r.get("new") and r["compare"] != "1w" and r not in movers]
    for r in new:
        L.append(f"- New release: **{r['label']}** {fmt_value(r['unit'], r['value'])} (prior {fmt_value(r['unit'], r['prev'])}). {r['line']}")
    L.append("")
    L.append("**Cross-checks (where markets agree or disagree):**")
    L.append("")
    for c in checks:
        L.append(f"- {c}")
    L.append("")

    L.append("## 30-second market rundown (for interviews)")
    L.append("")
    L.append("If someone asks \"what's going on in the markets?\", here are the facts to say out loud. Add one opinion of your own.")
    L.append("")
    L.append("> " + rundown(d, fed, sectors))
    L.append("")

    if cal:
        L.append(f"## Coming up (next {CAL_DAYS} days): Fed meetings and big data releases")
        L.append("")
        L.append("| Date | Release | Source |\n|---|---|---|")
        for e in sorted(cal, key=lambda e: e["date"]):
            L.append(f"| {e['date'].strftime('%a %b %d')} | {e['event']} | {e['source']} |")
        L.append("")

    for grp in GROUP_ORDER + sorted({r["group"] for r in d.values()} - set(GROUP_ORDER)):
        rows = [r for r in d.values() if r["group"] == grp]
        if rows:
            L.append(f"## {grp}")
            L.append("")
            L.append(table(rows))
            L.append("")

    if fed is not None and len(fed):
        L.append("## What the market expects from the Fed (fed funds futures)")
        L.append("")
        L.append("Each month's futures contract pays out on that month's average fed funds rate, so 100 minus its price is the "
                 "market's bet vs today's effective rate. Starts next month, because this month's contract mixes days already past.")
        L.append("")
        L.append("| Month | Expected fed funds | vs today | Moves priced (25 bp each; + hikes, - cuts) | Change in 1w |\n|---|---|---|---|---|")
        for _, f in fed.iterrows():
            wk = "n/a" if pd.isna(f["chg_1w_bp"]) else f"{f['chg_1w_bp']:+.0f} bp"
            L.append(f"| {f['month'].strftime('%b %Y')} | {f['implied']:.2f}% | {f['vs_now_bp']:+.0f} bp | {f['vs_now_bp'] / 25:+.1f} | {wk} |")
        L.append("")

    if sectors is not None and len(sectors):
        L.append("## Sector scoreboard (ETFs, best week first)")
        L.append("")
        L.append("| ETF | Sector | 1 week | 1 month | Year to date |\n|---|---|---|---|---|")
        for _, s in sectors.iterrows():
            f = lambda v: "n/a" if v is None or pd.isna(v) else f"{v:+.1f}%"   # noqa: E731
            L.append(f"| {s['ticker']} | {s['name']} | {f(s['1w'])} | {f(s['1m'])} | {f(s['ytd'])} |")
        L.append("")

    if bk is not None and len(bk):
        L.append("## Bankruptcy filings by public companies (SEC 8-K Item 1.03, per week)")
        L.append("")
        L.append("Counts companies that told the SEC about a bankruptcy event (a new Chapter 11 or Chapter 7, a confirmed plan, a "
                 "receivership). Public companies only, so it's a small, early slice of all US bankruptcies. "
                 "Names are in data/deals/LATEST.md.")
        L.append("")
        L.append("| Week ending | Companies | Examples |\n|---|---|---|")
        for _, b in bk.sort_values("week_ending", ascending=False).iterrows():
            L.append(f"| {b['week_ending']} | {b['companies']} | {b['names']} |")
        L.append("")

    L.append("## How to use this")
    L.append("")
    L.append("- **Stock pitch:** put the relevant numbers in your 'macro backdrop' or risk slide (e.g. the 10-year for a long-duration "
             "growth stock, oil for an airline, the dollar for a multinational, mortgage rates for a homebuilder).")
    L.append("- **Restructuring case:** junk/CCC spreads and the high-yield yield tell you whether a refinancing is realistic or "
             "whether the company is headed for a debt swap or Chapter 11.")
    L.append("- **Interviews:** read the 30-second rundown out loud before any superday or coffee chat.")
    L.append("- History of every number: data/macro/history.csv. Change what's tracked: macro.yaml.")
    backups = [r for r in d.values() if r.get("source") not in (None, "FRED")]
    if backups:
        L.append("")
        L.append("_FRED was refusing requests, so these came straight from the agency that publishes them: "
                 + ", ".join(f"{r['label']} ({r['source']})" for r in backups) + "._")
    if failures:
        last = last_known(os.path.join(OUT, "history.csv"))
        old = [f"{lab}: {last[lab]}" for lab in failures if lab in last]
        if old:
            L.append("")
            L.append("_Last known values for the missing numbers (NOT this week's): " + "; ".join(old) + "._")
        L.append("")
        L.append(f"_Could not reach this week: {', '.join(failures)}. The rest of the report is complete; see data/macro/run_log.csv._")
    return "\n".join(L) + "\n"


# ---------------------------------------------------------------------------
# 7. Saving history
# ---------------------------------------------------------------------------
def last_known(hist_path):
    """label -> 'value (as of date)' from the newest saved run, for numbers that didn't come back."""
    if not os.path.exists(hist_path):
        return {}
    h = pd.read_csv(hist_path)
    units = {s["id"]: s["unit"] for s in load_cfg()["series"]}
    h = h[h["id"].isin(units)].sort_values("run_date").drop_duplicates("id", keep="last")
    return {r["label"]: f"{fmt_value(units[r['id']], r['value'])} (as of {r['obs_date']})" for _, r in h.iterrows()}


def needs_retry(path):
    """Did today's latest attempt miss any FRED number, or use a backup? (No attempt today = yes.)"""
    if not os.path.exists(path):
        return True
    lg = pd.read_csv(path).fillna("")
    lg = lg[(lg["run_date"] == RUN.isoformat()) & (lg["source"] == "fred")].drop_duplicates("item", keep="last")
    return bool(lg.empty or (lg["status"] == "FAIL").any() or lg["detail"].astype(str).str.startswith("backup").any())


def mark_new_releases(d, hist_path):
    """A monthly number is NEW if its date differs from the one we saved on the previous run."""
    if not os.path.exists(hist_path):
        return
    h = pd.read_csv(hist_path)
    if h.empty:
        return
    prev_run = h[h["run_date"] < RUN.isoformat()]
    if prev_run.empty:
        return
    prev_run = prev_run[prev_run["run_date"] == prev_run["run_date"].max()].set_index("id")
    for k, r in d.items():
        if r["compare"] != "1w" and k in prev_run.index:
            r["new"] = str(prev_run.loc[k, "obs_date"]) != str(r["obs_date"])


def save(d, report, sectors, fed, bk):
    os.makedirs(os.path.join(OUT, "reports"), exist_ok=True)
    with open(os.path.join(OUT, "LATEST.md"), "w") as f:
        f.write(report)
    with open(os.path.join(OUT, "reports", f"{RUN.isoformat()}.md"), "w") as f:
        f.write(report)
    rows = [{"run_date": RUN.isoformat(), "id": r["id"], "label": r["label"], "obs_date": r["obs_date"],
             "value": r["value"], "change": r["chg"], "compare": r["compare"], "pctile_5y": r["pctile"]} for r in d.values()]
    for _, s in (sectors if sectors is not None else pd.DataFrame()).iterrows():
        rows.append({"run_date": RUN.isoformat(), "id": f"sector_{s['ticker']}", "label": s["name"], "obs_date": RUN,
                     "value": s["ytd"], "change": s["1w"], "compare": "1w %", "pctile_5y": None})
    for _, f in (fed if fed is not None else pd.DataFrame()).iterrows():
        rows.append({"run_date": RUN.isoformat(), "id": f"fedfut_{f['month']:%Y-%m}", "label": "Expected fed funds",
                     "obs_date": RUN, "value": f["implied"], "change": f["chg_1w_bp"], "compare": "1w bp", "pctile_5y": None})
    if bk is not None and len(bk):
        b = bk.iloc[-1]
        rows.append({"run_date": RUN.isoformat(), "id": "bankruptcy_8k", "label": "Bankruptcy 8-Ks (week)",
                     "obs_date": b["week_ending"], "value": b["companies"], "change": None, "compare": "", "pctile_5y": None})
    append(os.path.join(OUT, "history.csv"), pd.DataFrame(rows), key=["run_date", "id"])
    append(os.path.join(OUT, "run_log.csv"), pd.DataFrame(LOG))


def append(path, df, key=None):
    if df.empty:
        return
    if os.path.exists(path):
        old = pd.read_csv(path)
        df = pd.concat([old, df.astype(object)], ignore_index=True)
        if key:
            df = df.drop_duplicates(subset=key, keep="last")
    df.to_csv(path, index=False)


# ---------------------------------------------------------------------------
# 8. Main
# ---------------------------------------------------------------------------
def collect(cfg):
    years = int(cfg.get("lookback_years", 5))
    start = RUN - dt.timedelta(days=365 * (years + 1) + 30)
    d, failures = {}, []

    # FRED series, one request each (with official backups, see altdata/fred.py).
    for item in [s for s in cfg["series"] if s["source"] == "fred"]:
        try:
            series, where = fetch_fred(item["code"], start)
            d[item["id"]] = describe(item, series, years)
            d[item["id"]]["source"] = where
            log("fred", item["code"], True, "" if where == "FRED" else f"backup: {where}")
        except Exception as e:  # noqa: BLE001
            log("fred", item["code"], False, e)
            failures.append(item["label"])

    # Yahoo: indexes, commodities, sectors and fed funds futures in one download.
    yf_items = [s for s in cfg["series"] if s["source"] == "yf"]
    months = fed_futures_tickers(int(cfg.get("fed_futures_months", 8)))
    codes = [s["code"] for s in yf_items] + list((cfg.get("sectors") or {}).keys()) + [t for _, t in months] + ["SPY"]
    close = pd.DataFrame()
    try:
        close = fetch_yf(codes)
        log("yahoo", f"{len(codes)} tickers", True, f"{close.notna().any().sum()} returned")
    except Exception as e:  # noqa: BLE001
        log("yahoo", "download", False, e)
        failures.append("Yahoo Finance")
    for item in yf_items:
        try:
            s = close[item["code"]].dropna() if item["code"] in close.columns else pd.Series(dtype=float)
            if s.empty:
                raise ValueError("no prices")
            d[item["id"]] = describe(item, s, years)
            log("yahoo", item["code"], True)
        except Exception as e:  # noqa: BLE001
            log("yahoo", item["code"], False, e)
            failures.append(item["label"])
    sectors = returns_table(close, cfg.get("sectors") or {}) if not close.empty else None

    effr = d["ffr"]["value"] if "ffr" in d else None
    fed = None
    if effr is None and not close.empty:   # no FRED: use the nearest futures month as "today"
        first = [t for _, t in months if t in close.columns and close[t].notna().any()]
        effr = 100 - float(close[first[0]].dropna().iloc[-1]) if first else None
    try:
        fed = fed_path(close, months, effr) if not close.empty else None
        log("yahoo", "fed funds futures", fed is not None and len(fed) > 0, f"{0 if fed is None else len(fed)} months")
    except Exception as e:  # noqa: BLE001
        log("yahoo", "fed funds futures", False, e)

    spy_pe = None
    try:
        import yfinance as yf
        spy_pe = yf.Ticker("SPY").info.get("trailingPE")
        log("yahoo", "SPY P/E", bool(spy_pe), spy_pe)
    except Exception as e:  # noqa: BLE001
        log("yahoo", "SPY P/E", False, e)

    bk = None
    try:
        bk = bankruptcy_counts()
        log("sec", "bankruptcy 8-Ks", True, f"{int(bk['companies'].sum())} in 13 weeks")
    except Exception as e:  # noqa: BLE001
        log("sec", "bankruptcy 8-Ks", False, e)
        failures.append("SEC bankruptcy counts")

    cal = []
    global CAL_DAYS
    CAL_DAYS = int(cfg.get("calendar_days", 14))
    horizon = RUN + dt.timedelta(days=CAL_DAYS)
    keep = cfg.get("calendar_keep") or []
    for name, fn in [("FOMC", fomc_dates),
                     ("BLS", lambda: ics_events("https://www.bls.gov/schedule/news_release/bls.ics", "BLS", keep)),
                     ("BEA", lambda: ics_events("https://www.bea.gov/news/schedule/ics/online-calendar-subscription.ics", "BEA", keep))]:
        try:
            allev = fn()
            ev = [e for e in allev if RUN <= e["date"] <= horizon]
            if name == "FOMC" and not ev and allev:     # always show the next Fed meeting
                ev = [min(allev, key=lambda e: e["date"])]
            cal += ev
            log("calendar", name, True, f"{len(ev)} upcoming")
        except Exception as e:  # noqa: BLE001
            log("calendar", name, False, e)
            failures.append(f"{name} calendar")
    return d, sectors, fed, spy_pe, bk, cal, failures


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--retry", action="store_true", help="only run if today's earlier run missed FRED numbers")
    args = ap.parse_args()
    if args.retry and not needs_retry(os.path.join(OUT, "run_log.csv")):
        print("Today's earlier run got every FRED number; nothing to redo.")
        return
    cfg = load_cfg()
    print("Collecting macro and market numbers...")
    d, sectors, fed, spy_pe, bk, cal, failures = collect(cfg)
    if len(d) < len(cfg["series"]) / 2:
        print(f"Only {len(d)} of {len(cfg['series'])} numbers came back; not overwriting the report.", file=sys.stderr)
        append(os.path.join(OUT, "run_log.csv"), pd.DataFrame(LOG))
        sys.exit(1)
    mark_new_releases(d, os.path.join(OUT, "history.csv"))
    checks = []
    try:
        checks = cross_checks(d, sectors, bk, spy_pe)
    except Exception:  # noqa: BLE001
        traceback.print_exc()
    report = build_report(d, sectors, fed, bk, cal, checks, failures)
    save(d, report, sectors, fed, bk)
    print(f"Wrote data/macro/LATEST.md: {len(d)} numbers, {len(failures)} failed.")


if __name__ == "__main__":
    main()
