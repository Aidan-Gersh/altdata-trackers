"""prices.py: daily closing prices and dollar volume from Yahoo Finance (free, via yfinance)."""
import time

import pandas as pd


def yahoo_symbol(t):
    return str(t).replace(".", "-").upper()


def download(tickers, start, chunk=150, log=print):
    """Returns (close, dollar_volume_20d) DataFrames, columns = our tickers (not Yahoo's)."""
    import yfinance as yf
    tickers = sorted({str(t).upper() for t in tickers if isinstance(t, str) and t and t != "CASH"})
    ymap = {yahoo_symbol(t): t for t in tickers}
    syms = list(ymap)
    closes, vols = [], []

    def grab(part, threads=True):
        for attempt in range(3):
            try:
                px = yf.download(part, start=str(start), interval="1d", auto_adjust=True, progress=False,
                                 threads=threads, group_by="column")
                if px is None or px.empty:
                    return
                c = px["Close"]
                v = px["Volume"]
                if isinstance(c, pd.Series):
                    c, v = c.to_frame(part[0]), v.to_frame(part[0])
                c = c.dropna(axis=1, how="all")
                closes.append(c)
                vols.append(v[c.columns])
                return
            except Exception as e:  # noqa: BLE001  (Yahoo hiccup: wait and retry)
                log(f"  prices {part[:3]}...: {e}; retrying")
                time.sleep(10 * (attempt + 1))

    # benchmarks first and on their own: the run is useless without them
    for b in ("SPY", "HYG"):
        if b in ymap:
            grab([b], threads=False)
    rest = [s for s in syms if s not in ("SPY", "HYG")]
    for i in range(0, len(rest), chunk):
        grab(rest[i:i + chunk])
        time.sleep(0.5)
    # second pass, slowly, for tickers a busy first pass dropped ("database is locked" etc.)
    got = set().union(*[set(c.columns) for c in closes]) if closes else set()
    miss = [s for s in syms if s not in got]
    if miss and len(miss) < 1500:
        log(f"  prices: retrying {len(miss)} tickers one batch at a time")
        for i in range(0, len(miss), 40):
            grab(miss[i:i + 40], threads=False)
    if not closes:
        return pd.DataFrame(), pd.DataFrame()
    close = pd.concat(closes, axis=1)
    vol = pd.concat(vols, axis=1)
    close = close.loc[:, ~close.columns.duplicated()]
    vol = vol.loc[:, ~vol.columns.duplicated()]
    close.index = pd.to_datetime(close.index).tz_localize(None).normalize()
    vol.index = close.index
    close = close.dropna(axis=1, how="all").rename(columns=ymap)
    vol = vol.rename(columns=ymap).reindex(columns=close.columns)
    # Yahoo sometimes returns a lone bad print (a 100x spike for one day). Blank out one-day
    # moves of more than +400% / -80% that fully reverse the next day.
    r = close.pct_change(fill_method=None)
    spike = ((r > 4) & (r.shift(-1) < -0.75)) | ((r < -0.8) & (r.shift(-1) > 3))
    close = close.mask(spike)
    dv = (close * vol).rolling(20, min_periods=5).mean()
    return close, dv
