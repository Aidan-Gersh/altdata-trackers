"""
contracts.py: federal contracts (USAspending.gov) and patents (USPTO) for a company.

WHY THIS IS USEFUL FOR A PITCH
    * Government contracts: for defense, IT services, healthcare, construction and a lot of
      "boring" industrials, a big new award shows up on USAspending.gov days after signing,
      often before the company mentions it. Quarterly obligations are a revenue proxy.
      SUBCONTRACTS are the hidden gem: they show which prime contractor (Lockheed, Booz
      Allen...) is passing work to your company, which most people never look at.
    * Patents: what a company is quietly working on. A burst of applications in a new
      technology class, or a sudden drop in filings, is an R&D signal years before revenue.
      Published applications appear ~18 months after filing; grants come later.

SOURCES (free)
    USAspending.gov API: no key needed.
    USPTO Open Data Portal API (api.uspto.gov): needs a free API key (see CONTRACTS_PATENTS.md).
"""
import datetime as dt
import os
import time

import pandas as pd
import requests

from .common import post_json, _headers

USA = "https://api.usaspending.gov/api/v2"
CONTRACT_CODES = ["A", "B", "C", "D"]          # the 4 contract award types (not grants/loans)
AWARD_FIELDS = ["Award ID", "Recipient Name", "Award Amount", "Start Date", "End Date",
                "Awarding Agency", "Awarding Sub Agency", "Description"]
EXTRA_FIELDS = ["Last Modified Date", "Contract Award Type"]


# ---------------------------------------------------------------------------
# USAspending
# ---------------------------------------------------------------------------
def _award_search(payload):
    """POST to spending_by_award; if the extra fields are rejected, retry with the basic ones."""
    try:
        return post_json(f"{USA}/search/spending_by_award/", payload)
    except requests.HTTPError as e:
        if e.response is not None and e.response.status_code in (400, 422) and payload.get("fields") != AWARD_FIELDS:
            payload = {**payload, "fields": AWARD_FIELDS}
            return post_json(f"{USA}/search/spending_by_award/", payload)
        raise


def recent_awards(recipient, days=120, pages=3, award_types=CONTRACT_CODES):
    """
    Contracts with any activity (new award or modification) in the last `days`, biggest first.
    recipient: name as the government writes it, e.g. 'PALANTIR' (matches any recipient containing it).
    """
    end = dt.date.today()
    start = end - dt.timedelta(days=days)
    rows = []
    for page in range(1, pages + 1):
        payload = {"filters": {"recipient_search_text": [recipient], "award_type_codes": award_types,
                               "time_period": [{"start_date": start.isoformat(), "end_date": end.isoformat()}]},
                   "fields": AWARD_FIELDS + EXTRA_FIELDS, "limit": 100, "page": page,
                   "sort": "Award Amount", "order": "desc"}
        data = _award_search(payload)
        rows += data.get("results", [])
        if not (data.get("page_metadata") or {}).get("hasNext"):
            break
        time.sleep(0.5)
    df = pd.DataFrame(rows)
    if len(df):
        df["link"] = ["https://www.usaspending.gov/award/" + str(g) if g else "" for g in
                      df.get("generated_internal_id", pd.Series([""] * len(df)))]
        df = df.drop(columns=["internal_id", "generated_internal_id", "awarding_agency_id", "agency_slug"], errors="ignore")
    return df


def subawards(recipient, days=365, limit=100):
    """
    Subcontracts where the company is the SUB-recipient (it works under someone else's prime
    contract). Shows which primes depend on it / feed it work.
    """
    end = dt.date.today()
    start = end - dt.timedelta(days=days)
    fields = ["Sub-Award ID", "Sub-Awardee Name", "Sub-Award Date", "Sub-Award Amount", "Awarding Agency",
              "Prime Award ID", "Prime Recipient Name", "Sub-Award Description"]
    base = {"filters": {"recipient_search_text": [recipient], "award_type_codes": CONTRACT_CODES,
                        "time_period": [{"start_date": start.isoformat(), "end_date": end.isoformat()}]},
            "fields": fields, "limit": limit, "page": 1, "sort": "Sub-Award Amount", "order": "desc"}
    try:   # newer API style
        data = post_json(f"{USA}/search/spending_by_award/", {**base, "spending_level": "subawards"})
    except requests.HTTPError:
        data = post_json(f"{USA}/search/spending_by_award/", {**base, "subawards": True})
    df = pd.DataFrame(data.get("results", []))
    if len(df) and "Sub-Awardee Name" in df:
        # recipient_search_text can also match the PRIME's name: keep rows where the company is the sub
        df = df[df["Sub-Awardee Name"].fillna("").str.upper().str.contains(recipient.upper(), regex=False)]
    return df.drop(columns=["internal_id", "prime_award_internal_id", "prime_award_generated_internal_id"], errors="ignore")


def obligations_by_quarter(recipient, years=4):
    """Total contract $ obligated to the recipient per federal fiscal quarter (FY starts Oct 1)."""
    end = dt.date.today()
    start = dt.date(end.year - years, 10, 1)
    payload = {"group": "quarter", "filters": {
        "recipient_search_text": [recipient], "award_type_codes": CONTRACT_CODES,
        "time_period": [{"start_date": start.isoformat(), "end_date": end.isoformat()}]}}
    data = post_json(f"{USA}/search/spending_over_time/", payload)
    rows = [{"fiscal_year": int(r["time_period"]["fiscal_year"]), "quarter": int(r["time_period"].get("quarter") or 0),
             "obligated_usd": r.get("aggregated_amount") or 0.0} for r in data.get("results", [])]
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# USPTO Open Data Portal (patents)
# ---------------------------------------------------------------------------
ODP = "https://api.uspto.gov/api/v1/patent/applications/search"


def uspto_key():
    return os.environ.get("USPTO_API_KEY", "").strip()


def _odp(body, debug=False):
    """One search call. Returns (records, total). A search with no matches is a 404 at USPTO."""
    h = _headers({"X-API-KEY": uspto_key(), "Content-Type": "application/json"})
    for attempt in range(4):
        r = requests.post(ODP, json=body, headers=h, timeout=60)
        if r.status_code == 429:
            time.sleep(5 * (attempt + 1))
            continue
        break
    if r.status_code == 404:
        return [], 0
    if debug:
        print("USPTO", r.status_code, str(body)[:200], r.text[:300])
    r.raise_for_status()
    data = r.json()
    recs = data.get("patentFileWrapperDataBag") or data.get("results") or []
    return recs, int(data.get("count") or len(recs))


def _flatten(rec):
    m = rec.get("applicationMetaData") or {}
    cpc = m.get("cpcClassificationBag") or []
    return {
        "application": rec.get("applicationNumberText"),
        "title": m.get("inventionTitle"),
        "applicant": m.get("firstApplicantName") or ((m.get("applicantBag") or [{}])[0].get("applicantNameText")),
        "filed": m.get("filingDate"),
        "published": m.get("earliestPublicationDate"),
        "publication_no": m.get("earliestPublicationNumber"),
        "granted": m.get("grantDate"),
        "patent_no": m.get("patentNumber"),
        "status": m.get("applicationStatusDescriptionText"),
        "cpc": ";".join(c.replace(" ", "") for c in cpc[:6]) if isinstance(cpc, list) else str(cpc),
    }


def applicant_query(name):
    """Search text for 'first applicant name contains <name>'."""
    words = [w for w in name.replace(",", " ").split() if w]
    if len(words) == 1:
        return f"applicationMetaData.firstApplicantName:{words[0]}*"
    return f'applicationMetaData.firstApplicantName:"{name}"'


def patent_applications(name, limit=200, debug=False):
    """
    The company's most recently FILED (and published) US patent applications, newest first,
    including ones already granted. Returns (DataFrame, total number of applications).
    """
    body = {"q": applicant_query(name), "sort": [{"field": "applicationMetaData.filingDate", "order": "desc"}],
            "pagination": {"offset": 0, "limit": min(limit, 100)}}
    recs, total = _odp(body, debug)
    off = len(recs)
    while recs and off < min(limit, total):
        more, _ = _odp({**body, "pagination": {"offset": off, "limit": 100}}, debug)
        if not more:
            break
        recs += more
        off += len(more)
        time.sleep(1)
    df = pd.DataFrame([_flatten(r) for r in recs])
    if len(df):
        df = df[df["applicant"].fillna("").str.upper().str.contains(name.split()[0].upper(), regex=False)]
    return df.reset_index(drop=True), total


def patent_counts_by_year(name, field="filingDate", years=6, debug=False):
    """How many applications were filed (field='filingDate') or granted (field='grantDate') each year."""
    rows = []
    this = dt.date.today().year
    for y in range(this - years + 1, this + 1):
        body = {"q": applicant_query(name), "pagination": {"offset": 0, "limit": 1},
                "rangeFilters": [{"field": f"applicationMetaData.{field}", "valueFrom": f"{y}-01-01", "valueTo": f"{y}-12-31"}]}
        _, n = _odp(body, debug)
        rows.append({"year": y, field: n})
        time.sleep(0.6)
    return pd.DataFrame(rows)


def recent_grants(name, days=120, debug=False):
    end = dt.date.today()
    body = {"q": applicant_query(name), "sort": [{"field": "applicationMetaData.grantDate", "order": "desc"}],
            "rangeFilters": [{"field": "applicationMetaData.grantDate",
                              "valueFrom": (end - dt.timedelta(days=days)).isoformat(), "valueTo": end.isoformat()}],
            "pagination": {"offset": 0, "limit": 100}}
    recs, total = _odp(body, debug)
    return pd.DataFrame([_flatten(r) for r in recs]), total
