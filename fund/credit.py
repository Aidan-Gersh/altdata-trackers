"""
credit.py: the fund's BOND sleeve. Paper trades in US corporate bonds, priced weekly from
FINRA's free TRACE data (the same source and connection as bond_watch.py).

THREE STRATEGIES (each trade's reason is written to the trade journal)
    fallen_angel           Bonds just cut from investment grade (BBB-/Baa3 or better) to junk.
                           Many funds may only hold investment grade, so they all sell at once and
                           the price overshoots; studies find these bonds recover over months.
                           Confirmed = the bond tracker saw the downgrade happen; "probable" =
                           one agency just put it at the top junk notch while the other still has it
                           investment grade (a "split-rated crossover").
    insider_backed_credit  The company's insiders are buying its STOCK (insider cluster) while its
                           bonds trade below par. Equity ranks below bonds, so insiders buying
                           equity is a strong vote that the bonds get paid.
    activist_backed_credit An activist just took a stake; asset sales / a sale of the company often
                           take out discounted bonds at 100-101.

HOW RETURNS ARE COUNTED
    Bond return over a week = (new price - old price + coupon earned) / old price, where coupon
    earned = annual coupon x days / 365. A bond that stops trading keeps its last price.
    Credit NAV is marked weekly (bonds don't have clean daily closes for free).
    Benchmark: HYG, the biggest high-yield bond ETF.
"""
import datetime as dt
import os
import re

import numpy as np
import pandas as pd

from . import engine
from .live import issuer_matcher

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(ROOT, "data", "fund", "credit")
HOLD_COLS = ["cusip", "issuer", "ticker", "strategy", "coupon", "maturity", "entry_date", "entry_px", "last_px",
             "last_date", "weight", "rating", "why"]

SP_IG = ["AAA", "AA+", "AA", "AA-", "A+", "A", "A-", "BBB+", "BBB", "BBB-"]
MD_IG = ["Aaa", "Aa1", "Aa2", "Aa3", "A1", "A2", "A3", "Baa1", "Baa2", "Baa3"]


def clean_rating(r):
    return re.sub(r"\s*\(.*|\*.*|/.*|u$", "", str(r or "")).strip()


def is_ig(r):
    r = clean_rating(r)
    return r in SP_IG or r in MD_IG


# ---------------------------------------------------------------------------
# Data from FINRA
# ---------------------------------------------------------------------------
def universe(cfg_c, days=14):
    """Every non-convertible bond that traded in the last `days` days with a price in our range."""
    from bond_watch import Trace, compare, to_frame, FIELDS, STRUCTURED_NOTES
    tr = Trace()
    today = dt.date.today()
    since = (today - dt.timedelta(days=days)).isoformat()
    payload = {"fields": FIELDS, "sortFields": ["lastSalePrice"],
               "compareFilters": [compare("lastTradeDate", since, "GTE"),
                                  compare("maturityDate", (today + dt.timedelta(days=365)).isoformat(), "GREATER"),
                                  compare("lastSalePrice", cfg_c["min_price"], "GTE"),
                                  compare("lastSalePrice", 103, "LTE")]}
    df = to_frame(tr.query(payload, max_rows=60000))
    if df.empty:
        return df, tr
    df = df[(df["issuerName"] != "") & ~df["isConvertible"]]
    df = df[~df["issuerName"].str.contains(STRUCTURED_NOTES)]
    df = df[df["industryGroup"].fillna("").astype(str) != "BANK"]
    return df, tr


def price_of(tr, cusips):
    """Latest TRACE price for specific bonds (the ones we hold)."""
    from bond_watch import compare, to_frame, FIELDS
    out = {}
    for c in cusips:
        try:
            rows = tr.query({"fields": FIELDS, "compareFilters": [compare("cusip", c, "EQUAL")]}, max_rows=10)
            df = to_frame(rows)
            if len(df) and pd.notna(df["lastSalePrice"].iloc[0]):
                out[c] = (float(df["lastSalePrice"].iloc[0]), df["lastTradeDate"].iloc[0],
                          f"{df['moodysRating'].iloc[0]}/{df['standardAndPoorsRating'].iloc[0]}")
        except Exception as e:   # noqa: BLE001
            print(f"  price for {c} failed: {e}")
    return out


# ---------------------------------------------------------------------------
# Picking bonds
# ---------------------------------------------------------------------------
def fallen_angels(df, asof, changes):
    """{issuer: (strength, explanation)}"""
    out = {}
    if changes is not None and len(changes):
        ch = changes[(changes["direction"] == "Downgrade")
                     & (pd.to_datetime(changes["rating_date"], errors="coerce", format="mixed") >= asof - pd.Timedelta(days=120))]
        for r in ch.itertuples():
            if is_ig(r.old) and not is_ig(r.new) and clean_rating(r.new):
                out[r.issuer] = (1.0, f"{r.agency} cut it from {r.old} (investment grade) to {r.new} (junk) on {r.rating_date}.")
    recent = asof - pd.Timedelta(days=120)
    for iss, g in df.groupby("issuerName"):
        if iss in out:
            continue
        sp, md = clean_rating(g["standardAndPoorsRating"].iloc[0]), clean_rating(g["moodysRating"].iloc[0])
        spd = pd.to_datetime(g["standardAndPoorsRatingDate"].iloc[0], errors="coerce", format="mixed")
        mdd = pd.to_datetime(g["moodyRatingDate"].iloc[0], errors="coerce", format="mixed")
        if sp == "BB+" and pd.notna(spd) and spd >= recent and md in ("Baa3", "Baa2"):
            out[iss] = (0.6, f"S&P put it at BB+ (top junk notch) on {spd.date()} while Moody's still says {md} "
                             f"(investment grade): a probable fallen angel / split-rated crossover.")
        elif md == "Ba1" and pd.notna(mdd) and mdd >= recent and sp in ("BBB-", "BBB"):
            out[iss] = (0.6, f"Moody's put it at Ba1 (top junk notch) on {mdd.date()} while S&P still says {sp} "
                             f"(investment grade): a probable fallen angel / split-rated crossover.")
    return out


def deep_junk(rating):
    """True if either agency rates it CCC+/Caa1 or worse (in or near default territory)."""
    for part in str(rating or "").split("/"):
        r = clean_rating(part)
        if re.match(r"^(Caa\d|Ca|C|CCC[+-]?|CC|SD|D)$", r):
            return True
    return False


def junk_or_unrated(row):
    """At least one agency rates it below investment grade, or nobody rates it."""
    m, s = clean_rating(row["moodysRating"]), clean_rating(row["standardAndPoorsRating"])
    if not m and not s:
        return True
    return (m and not is_ig(m)) or (s and not is_ig(s))


def pick_bond(g, cfg_c, need_credit_risk=False):
    """The one bond per issuer we'd buy: in the price band, decent coupon, at least a year left and
    at most max_years (a long bond trading at 60 is usually a bet on interest rates, not on the
    company), the highest yield (most upside if the thesis is right)."""
    mat = pd.to_datetime(g["maturityDate"], errors="coerce", format="mixed")
    g = g[(g["lastSalePrice"] >= cfg_c["min_price"]) & (g["lastSalePrice"] <= cfg_c["max_price"])
          & (g["couponRate"].fillna(0) >= cfg_c["min_coupon"])
          & (mat <= pd.Timestamp.today() + pd.DateOffset(years=int(cfg_c.get("max_years", 10))))]
    if need_credit_risk and len(g):
        g = g[g.apply(junk_or_unrated, axis=1)]
    g = g[g["lastSaleYield"].fillna(0) < 40]           # yields above 40% = priced for default
    g = g[~(g["moodysRating"] + "/" + g["standardAndPoorsRating"]).map(deep_junk)]
    if g.empty:
        return None
    return g.sort_values("lastSaleYield", ascending=False).iloc[0]


def candidates(df, asof, events, sigtab, match, changes, cfg):
    """Rank candidate bonds. events = all equity signal events (for the cross-asset strategies)."""
    c = cfg["credit"]
    strat = c["strategies"]
    rows = []
    # cross-asset: which tickers have a live insider cluster / activist stake right now?
    live_sig = {}
    if events is not None and len(events):
        sc = engine.score_book(events[events["signal"].isin(["insider_cluster", "activist_13d"])], asof, sigtab)
        for r in sc.itertuples() if len(sc) else []:
            for p in r.parts:
                live_sig.setdefault(r.ticker, []).append(p)
    df = df.copy()
    df["ticker"] = df["issuerName"].map(match)
    angels = fallen_angels(df, asof, changes)
    for iss, g in df.groupby("issuerName"):
        reasons = []
        if iss in angels and "fallen_angel" in strat:
            st, why = angels[iss]
            reasons.append(("fallen_angel", strat["fallen_angel"]["weight"] * st, why))
        t = g["ticker"].iloc[0]
        for p in live_sig.get(t, []) if isinstance(t, str) else []:
            s = "insider_backed_credit" if p["signal"] == "insider_cluster" else "activist_backed_credit"
            if s in strat:
                reasons.append((s, strat[s]["weight"] * p["strength"], f"Equity signal on {t}: {p['detail']}"))
        if not reasons:
            continue
        # insider/activist-backed trades only make sense if the bond carries real credit risk
        # (an AA-rated bond below par is just an interest-rate story)
        b = pick_bond(g, c, need_credit_risk=reasons[0][0] != "fallen_angel" and not any(r[0] == "fallen_angel" for r in reasons))
        if b is None:
            continue
        reasons.sort(key=lambda x: -x[1])
        rows.append(dict(cusip=b["cusip"], issuer=iss, ticker=t if isinstance(t, str) else "",
                         strategy=reasons[0][0], score=sum(x[1] for x in reasons),
                         coupon=float(b["couponRate"]), maturity=b["maturityDate"], price=float(b["lastSalePrice"]),
                         yld=float(b["lastSaleYield"]) if pd.notna(b["lastSaleYield"]) else None,
                         rating=f"{b['moodysRating'] or '-'}/{b['standardAndPoorsRating'] or '-'}",
                         reasons=reasons))
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# The weekly credit step
# ---------------------------------------------------------------------------
def bond_return(p0, p1, coupon, days):
    return (p1 + (coupon or 0) * days / 365.0) / p0 - 1


def step(asof, cfg, events, sigtab, sec_tickers, log=print):
    """Mark the bond book to market, decide sells/buys, save. Returns (nav row, actions, status)."""
    os.makedirs(OUT, exist_ok=True)
    c = cfg["credit"]
    hp = os.path.join(OUT, "holdings.csv")
    navp = os.path.join(OUT, "nav.csv")
    hold = pd.read_csv(hp, dtype={"cusip": str}) if os.path.exists(hp) else pd.DataFrame(columns=HOLD_COLS)
    navh = pd.read_csv(navp) if os.path.exists(navp) else pd.DataFrame(columns=["date", "nav", "bonds", "invested"])
    status, actions = [], []
    df, tr = universe(c)
    status.append(("credit: FINRA bond universe", "PASS" if len(df) else "FAIL", f"{len(df):,} bonds priced {c['min_price']}-103"))
    match = issuer_matcher(sec_tickers) if sec_tickers is not None else (lambda x: None)

    # 1. mark what we hold
    nav = float(navh["nav"].iloc[-1]) if len(navh) else 1.0
    last_date = pd.Timestamp(navh["date"].iloc[-1]) if len(navh) else asof
    if len(hold):
        px = df.set_index("cusip")[["lastSalePrice", "lastTradeDate", "moodysRating", "standardAndPoorsRating"]] if len(df) else pd.DataFrame()
        missing = [x for x in hold["cusip"] if x not in px.index]
        extra = price_of(tr, missing) if missing else {}
        pnl = 0.0
        days = max((asof - last_date).days, 0)
        for i, r in hold.iterrows():
            if r["cusip"] in px.index:
                p1 = float(px.loc[r["cusip"], "lastSalePrice"])
                hold.at[i, "rating"] = f"{px.loc[r['cusip'], 'moodysRating'] or '-'}/{px.loc[r['cusip'], 'standardAndPoorsRating'] or '-'}"
            elif r["cusip"] in extra:
                p1 = extra[r["cusip"]][0]
                hold.at[i, "rating"] = extra[r["cusip"]][2]
            else:
                p1 = float(r["last_px"])     # no trade this week: keep the last price
            pnl += float(r["weight"]) * bond_return(float(r["last_px"]), p1, float(r["coupon"]), days)
            hold.at[i, "last_px"] = p1
            hold.at[i, "last_date"] = asof.date().isoformat()
        nav *= 1 + pnl

    # 2. exits
    keep = []
    for i, r in hold.iterrows():
        age_w = (asof - pd.Timestamp(r["entry_date"])).days / 7
        total = bond_return(float(r["entry_px"]), float(r["last_px"]), float(r["coupon"]), (asof - pd.Timestamp(r["entry_date"])).days)
        why = None
        if total <= c["stop_loss"]:
            why = f"stop-loss: down {total:.0%} including coupons since we bought at {r['entry_px']:.1f}"
        elif age_w >= c["hold_weeks"]:
            why = f"held the planned {c['hold_weeks']} weeks; result {total:+.1%} including coupons"
        elif float(r["last_px"]) >= 99.5:
            why = f"back near par ({r['last_px']:.1f}): most of the upside is used up; result {total:+.1%}"
        elif deep_junk(r.get("rating", "")):
            why = f"rating fell to {r['rating']} (deep junk): the thesis is broken; result {total:+.1%}"
        if why:
            actions.append(dict(date=asof, sleeve="credit", ticker=r["ticker"] if isinstance(r["ticker"], str) else "",
                                instrument=f"{r['issuer']} {float(r['coupon']):.2f}% {str(r['maturity'])[:4]} (CUSIP {r['cusip']})",
                                action="SELL", side="long", weight=0.0, prev_weight=float(r["weight"]), reason=why,
                                detail=r["why"], result=total))
            nav *= 1 - c["trading_cost_bps"] / 1e4 * float(r["weight"])
        else:
            keep.append(r)
    hold = pd.DataFrame(keep, columns=HOLD_COLS) if keep else pd.DataFrame(columns=HOLD_COLS)

    # 3. buys
    cand = candidates(df, asof, events, sigtab, match, _changes(), cfg) if len(df) else pd.DataFrame()
    status.append(("credit: candidate bonds", "PASS", f"{len(cand)} candidates"))
    room = c["max_bonds"] - len(hold)
    if len(cand) and room > 0:
        held_t = set(hold["ticker"].dropna().astype(str)) - {""}
        cand = cand[~cand["cusip"].isin(hold["cusip"]) & ~cand["issuer"].isin(hold["issuer"])
                    & ~cand["ticker"].astype(str).isin(held_t)]
        cand = cand.sort_values("score", ascending=False)
        # one bond per company (FINRA lists "X INC" and "X INC NEW" as different issuers)
        cand = pd.concat([cand[cand["ticker"] == ""], cand[cand["ticker"] != ""].drop_duplicates("ticker")])
        cand = cand.sort_values("score", ascending=False).head(room)
        for r in cand.itertuples():
            reason_txt = " ".join(f"[{s.replace('_', ' ')}] {w}" for s, _, w in r.reasons)
            strat_why = c["strategies"][r.strategy]["why"].strip()
            w = min(c["max_bond_weight"], 1.0 / c["max_bonds"])
            hold = pd.concat([hold, pd.DataFrame([dict(cusip=r.cusip, issuer=r.issuer, ticker=r.ticker, strategy=r.strategy,
                                                       coupon=r.coupon, maturity=r.maturity, entry_date=asof.date().isoformat(),
                                                       entry_px=r.price, last_px=r.price, last_date=asof.date().isoformat(),
                                                       weight=w, rating=r.rating, why=reason_txt)])], ignore_index=True)
            y = f", yield {r.yld:.1f}%" if r.yld is not None else ""
            actions.append(dict(date=asof, sleeve="credit", ticker=r.ticker,
                                instrument=f"{r.issuer} {r.coupon:.2f}% {str(r.maturity)[:4]} (CUSIP {r.cusip})",
                                action="BUY", side="long", weight=w, prev_weight=0.0,
                                reason=f"{r.strategy.replace('_', ' ')}: bought at {r.price:.1f}{y}, rated {r.rating}. {strat_why}",
                                detail=reason_txt, result=None))
            nav *= 1 - c["trading_cost_bps"] / 1e4 * w
    invested = float(hold["weight"].sum()) if len(hold) else 0.0
    navh = pd.concat([navh[navh["date"] != asof.date().isoformat()],
                      pd.DataFrame([dict(date=asof.date().isoformat(), nav=nav, bonds=len(hold), invested=invested)])])
    hold.to_csv(hp, index=False)
    navh.to_csv(navp, index=False)
    return navh, hold, actions, status


def _changes():
    p = os.path.join(ROOT, "data", "bonds", "rating_changes.csv")
    try:
        return pd.read_csv(p)
    except Exception:   # noqa: BLE001
        return None
