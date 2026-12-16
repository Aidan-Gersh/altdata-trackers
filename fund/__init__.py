"""The paper hedge fund (fund.py). See FUND.md for the plain-English guide.

    engine.py   scoring signals, picking positions, sizing, NAV and attribution (pure math, no internet)
    live.py     reads the other trackers' newest findings and turns them into signal events
    history.py  rebuilds years of past signal events from free sources, for the backtest
    credit.py   the bond sleeve (FINRA TRACE prices)
    report.py   LATEST.md, the trade journal, charts and the HTML performance page
"""
