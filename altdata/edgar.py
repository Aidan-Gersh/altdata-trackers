"""
edgar.py: SEC filings, three ways.

  1. full_text_search("phrase")  -> every filing since 2001 that contains an exact phrase.
     This is the most underrated alt-data tool there is. Examples:
       * full_text_search('"Hims & Hers"', forms="10-K")   -> which OTHER companies name them
         as a customer, supplier or competitor (supply-chain map nobody tracks)
       * full_text_search('"going concern"', ciks=...)    -> distress language appearing
       * full_text_search('"GLP-1"', forms="10-Q")         -> how many companies now cite
         a trend, by quarter (adoption curve)
     Phrases in double quotes match exactly. Combine with forms= and dates.

  2. financial_series("ABNB", "AccountsReceivableNetCurrent") -> a line item over every
     quarter, straight from the XBRL data companies file. compare_growth() lines up two or
     more items so you can spot when relationships break (e.g. receivables growing far
     faster than revenue, or PP&E vs. contract assets, the Samsung Biologics style check).

  3. recent_filings("ABNB") -> the list of latest filings (8-K events, Form 4 insider trades,
     S-1/S-3 for share sales, 13D activist stakes).

IMPORTANT: put your name + email in altdata/config.py. The SEC blocks requests without one.
The SEC allows about 10 requests per second; these functions stay well under that.

HOW TO RUN
    python -m altdata.edgar ABNB
"""
import sys
import time

import pandas as pd

from .common import get_json, save

_TICKERS = None


def cik_for(ticker):
    """Turn a ticker (ABNB) into the SEC's company number (CIK)."""
    global _TICKERS
    if _TICKERS is None:
        data = get_json("https://www.sec.gov/files/company_tickers.json")
        _TICKERS = {v["ticker"].upper(): (int(v["cik_str"]), v["title"]) for v in data.values()}
    t = ticker.upper().replace(".", "-")
    if t not in _TICKERS:
        raise ValueError(f"{ticker} not found in the SEC ticker list (foreign companies often aren't).")
    return _TICKERS[t][0]


# ---------------------------------------------------------------------------
# 1. Full-text search
# ---------------------------------------------------------------------------
def full_text_search(query, forms=None, start=None, end=None, ciks=None, max_hits=500, include_amendments=False):
    """
    Search the text of every SEC filing since 2001.
      query  : words or "exact phrases" (keep the inner double quotes)
      forms  : e.g. "10-K" or "10-K,10-Q,8-K"
      start/end : "YYYY-MM-DD"
      ciks   : a company number (or list) to search only that company's filings
      include_amendments : SEC search treats "10-K" as also meaning "10-K/A". Amendments are
                           mostly director bios and pay tables (noise), so they're dropped
                           unless you set this to True.
    Returns one row per matching document with company, form, date, the file name, whether
    the hit is in an exhibit (contracts, agreements: often the juiciest part) and a link.
    """
    params = {"q": query}
    if forms:
        params["forms"] = forms
    if start or end:
        params.update({"dateRange": "custom", "startdt": start or "2001-01-01", "enddt": end or pd.Timestamp.today().strftime("%Y-%m-%d")})
    if ciks:
        ciks = ciks if isinstance(ciks, (list, tuple)) else [ciks]
        params["ciks"] = ",".join(f"{int(c):010d}" for c in ciks)
    rows, frm = [], 0
    while frm < max_hits:
        params["from"] = frm
        data = get_json("https://efts.sec.gov/LATEST/search-index", params=params)
        hits = data.get("hits", {}).get("hits", [])
        if not hits:
            break
        for h in hits:
            s = h["_source"]
            adsh, fname = h["_id"].split(":", 1)
            cik = int(s["ciks"][0]) if s.get("ciks") else None
            rows.append({
                "company": (s.get("display_names") or [""])[0],
                "cik": cik,
                "form": s.get("form") or s.get("file_type"),
                "filed": s.get("file_date"),
                "period": s.get("period_ending"),
                "file": fname,
                "exhibit": (s.get("file_type") or "").upper().startswith("EX"),
                "file_type": s.get("file_type") or "",
                "description": s.get("file_description") or "",
                "items": ",".join(s.get("items") or []),
                "accession": adsh,
                "url": f"https://www.sec.gov/Archives/edgar/data/{cik}/{adsh.replace('-', '')}/{fname}" if cik else None,
            })
        frm += len(hits)
        if frm >= data.get("hits", {}).get("total", {}).get("value", 0):
            break
        time.sleep(0.3)
    df = pd.DataFrame(rows)
    if len(df):
        df["filed"] = pd.to_datetime(df["filed"])
        if not include_amendments:
            df = df[~df["form"].fillna("").str.endswith("/A")].reset_index(drop=True)
    return df


def hits_by_quarter(results):
    """How many filings mentioned the phrase each quarter: an adoption/worry curve."""
    if results.empty:
        return results
    return results.set_index("filed").resample("QE").size().rename("filings").reset_index()


# ---------------------------------------------------------------------------
# 2. XBRL financial line items (the "forensic" data)
# ---------------------------------------------------------------------------
def company_facts(ticker):
    """Everything the company has ever tagged in XBRL (big dictionary)."""
    return get_json(f"https://data.sec.gov/api/xbrl/companyfacts/CIK{cik_for(ticker):010d}.json")


def list_items(ticker, contains=""):
    """
    What line items (XBRL 'concepts') does this company report? Use contains= to filter,
    e.g. list_items("ABNB", "Receivable"). Use the 'concept' value in financial_series().
    """
    facts = company_facts(ticker)
    rows = []
    for taxonomy, items in facts.get("facts", {}).items():
        for concept, info in items.items():
            label = info.get("label") or ""
            if contains.lower() in (concept + label).lower():
                n = sum(len(v) for v in info.get("units", {}).values())
                rows.append({"taxonomy": taxonomy, "concept": concept, "label": label, "data_points": n})
    return pd.DataFrame(rows).sort_values("data_points", ascending=False)


# Companies don't all use the same name for the same line item, and some switch names over
# time (Airbnb reported "AccountsReceivableGrossCurrent" until 2025, then "...NetCurrent").
# When you ask for one of these, every name in its group is tried and the results are merged.
ALIASES = {
    "Revenues": ["Revenues", "RevenueFromContractWithCustomerExcludingAssessedTax",
                 "RevenueFromContractWithCustomerIncludingAssessedTax", "SalesRevenueNet", "SalesRevenueServicesNet"],
    "AccountsReceivableNetCurrent": ["AccountsReceivableNetCurrent", "AccountsReceivableGrossCurrent",
                                     "ReceivablesNetCurrent", "AccountsReceivableNet"],
    "PropertyPlantAndEquipmentNet": ["PropertyPlantAndEquipmentNet",
                                     "PropertyPlantAndEquipmentAndFinanceLeaseRightOfUseAssetAfterAccumulatedDepreciationAndAmortization"],
    "DeferredRevenueCurrent": ["DeferredRevenueCurrent", "ContractWithCustomerLiabilityCurrent", "ContractWithCustomerLiability"],
    "ContractWithCustomerAssetNetCurrent": ["ContractWithCustomerAssetNetCurrent", "ContractWithCustomerAssetNet"],
    "InventoryNet": ["InventoryNet", "InventoryGross"],
    "CostOfRevenue": ["CostOfRevenue", "CostOfGoodsAndServicesSold", "CostOfGoodsSold"],
    "NetIncomeLoss": ["NetIncomeLoss", "ProfitLoss"],
    "PaymentsToAcquirePropertyPlantAndEquipment": ["PaymentsToAcquirePropertyPlantAndEquipment",
                                                   "PaymentsToAcquireProductiveAssets"],
}


def _raw_points(facts, concept):
    """All reported values for one exact concept name (or None if the company never uses it)."""
    for taxonomy in ("us-gaap", "ifrs-full", "dei"):
        info = facts.get("facts", {}).get(taxonomy, {}).get(concept)
        if info:
            unit = next(iter(info["units"]))
            return pd.DataFrame(info["units"][unit])
    return None


def financial_series(ticker, concept, quarterly=True, facts=None):
    """
    One line item over time, de-duplicated (companies repeat old numbers in new filings).
      Balance-sheet items (assets, receivables, PP&E) are point-in-time: one value per quarter end.
      Income/cash-flow items (revenue, capex) are over a period: quarterly=True keeps ~3-month
      periods; Q4 is usually only reported for the full year, so it's filled in as FY minus Q1-Q3.
    Common items (see ALIASES above) automatically try the other names companies use.
    """
    facts = facts or company_facts(ticker)
    names = ALIASES.get(concept, [concept])
    found = []
    for order, name in enumerate(names):
        pts = _raw_points(facts, name)
        if pts is not None:
            pts["name"] = name
            found.append((-pts["end"].nunique(), order, name, pts))
    if not found:
        raise ValueError(f"{ticker} doesn't report {concept}. Try list_items('{ticker}', 'part of the name').")
    # Use the name with the LONGEST history for every period it covers, and only fill gaps
    # from the other names. Mixing names period by period could splice e.g. gross and net
    # receivables together and create a fake jump.
    found.sort(key=lambda f: (f[0], f[1]))
    frames = []
    for rank, (_, _, name, pts) in enumerate(found):
        pts["rank"] = rank
        frames.append(pts)
    if len(found) > 1:
        print(f"  {concept}: using {found[0][2]}" + "".join(f", gaps filled from {f[2]}" for f in found[1:]))
    df = pd.concat(frames, ignore_index=True)
    df["end"] = pd.to_datetime(df["end"])
    keys = [c for c in ("start", "end") if c in df.columns]
    if "start" not in df.columns:
        df["start"] = None
    # best-ranked name wins; within a name, the newest filing wins
    df = df.sort_values(["rank", "filed"], ascending=[False, True]).drop_duplicates(subset=keys, keep="last")
    if "start" in df.columns and df["start"].notna().any():
        df = df[df["start"].notna()].copy()
        df["start"] = pd.to_datetime(df["start"])
        df["days"] = (df["end"] - df["start"]).dt.days
        if quarterly:
            q = df[df["days"].between(80, 100)][["end", "val"]]
            fy = df[df["days"].between(350, 380)][["end", "val"]]
            # derive missing Q4 = full year minus the three quarters inside that year
            extra = []
            for _, r in fy.iterrows():
                if (q["end"] == r["end"]).any():
                    continue
                inside = q[(q["end"] > r["end"] - pd.Timedelta(days=370)) & (q["end"] < r["end"])]
                if len(inside) == 3:
                    extra.append({"end": r["end"], "val": r["val"] - inside["val"].sum()})
            df = pd.concat([q, pd.DataFrame(extra)], ignore_index=True)
        else:
            df = df[df["days"].between(350, 380)][["end", "val"]]
    else:
        df = df[["end", "val"]]
    df = df.drop_duplicates("end").sort_values("end").rename(columns={"val": concept}).reset_index(drop=True)
    return df


def compare_growth(ticker, concepts, periods_back=4):
    """
    Line up several line items by quarter and show each one's growth vs. `periods_back`
    quarters earlier (4 = year-over-year). The interesting rows are where two items that
    normally move together start diverging.
    Example: compare_growth("ABNB", ["Revenues", "AccountsReceivableNetCurrent"])
    """
    facts = company_facts(ticker)
    table = None
    for c in concepts:
        s = financial_series(ticker, c, facts=facts)
        s[c] = s[c].astype(float)
        table = s if table is None else table.merge(s, on="end", how="outer")
    table = table.sort_values("end").reset_index(drop=True)
    for c in concepts:
        table[f"{c} growth %"] = (table[c].pct_change(periods_back, fill_method=None) * 100).round(1)
    if len(concepts) == 2:
        a, b = concepts
        table[f"gap (pts)"] = table[f"{a} growth %"] - table[f"{b} growth %"]
    return table


# ---------------------------------------------------------------------------
# 3. Recent filings
# ---------------------------------------------------------------------------
def recent_filings(ticker, forms=None, limit=100):
    """
    Latest filings. forms filter examples: ["8-K"], ["4"] (insider trades), ["SC 13D", "SC 13G"],
    ["S-3", "424B5"] (share sales). Returns date, form, description and a link.
    """
    cik = cik_for(ticker)
    data = get_json(f"https://data.sec.gov/submissions/CIK{cik:010d}.json")
    r = data["filings"]["recent"]
    df = pd.DataFrame({"filed": r["filingDate"], "form": r["form"], "description": r.get("primaryDocDescription"),
                       "items": r.get("items"), "accession": r["accessionNumber"], "doc": r["primaryDocument"]})
    df["url"] = [f"https://www.sec.gov/Archives/edgar/data/{cik}/{a.replace('-', '')}/{d}" for a, d in zip(df["accession"], df["doc"])]
    if forms:
        df = df[df["form"].isin(forms)]
    return df.drop(columns=["accession", "doc"]).head(limit).reset_index(drop=True)


if __name__ == "__main__":
    t = sys.argv[1] if len(sys.argv) > 1 else "ABNB"
    print(f"Latest 8-Ks for {t}:")
    print(recent_filings(t, forms=["8-K"], limit=5).to_string(index=False))
    for pair in (["Revenues", "AccountsReceivableNetCurrent"], ["Revenues", "DeferredRevenueCurrent"]):
        print(f"\n{pair[0]} vs. {pair[1]} growth (YoY):")
        try:
            print(compare_growth(t, pair).tail(6).to_string(index=False))
        except ValueError as e:
            print(e)
    name = cik_for(t) and _TICKERS[t.upper()][1]
    print(f'\nOther companies\' 10-Ks that mention "{name}" in the last 2 years:')
    hits = full_text_search(f'"{name}"', forms="10-K", start=str(pd.Timestamp.today().year - 2) + "-01-01")
    if len(hits):
        hits = hits[hits["cik"] != cik_for(t)]   # drop the company's own filings
    print(hits.head(10).to_string(index=False))
    save(hits, f"{t.lower()}_edgar_mentions")
