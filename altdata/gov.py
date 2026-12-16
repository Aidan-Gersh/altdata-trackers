"""
gov.py: government data that quietly records what companies are doing.

WHY THIS IS USEFUL FOR A PITCH
    Governments publish a paper trail of business activity, and almost nobody on the
    sell side reads it systematically:
      * FDA (openFDA): adverse-event reports for a drug or device (safety problem building?),
        recalls and enforcement actions, approvals.
      * ClinicalTrials.gov: every trial a pharma/biotech runs, with dates. Watch for trials
        that get delayed, terminated, or quietly enlarged (enrollment changes).
      * USAspending.gov: every federal contract and grant. Defense, IT services, healthcare
        and construction names live or die by this. Spending-by-quarter is a revenue proxy.
      * City building permits (Socrata open data): new stores, factories, data centers,
        and renovations show up in permits months before they show up in revenue.

HOW TO RUN
    python -m altdata.gov
"""
import datetime as dt

import pandas as pd

from .common import get_json, post_json, save

# ---------------------------------------------------------------------------
# FDA
# ---------------------------------------------------------------------------
FDA = "https://api.fda.gov"


def _drug_q(name):
    # openFDA's "openfda.brand_name" tag is missing for many newer drugs (e.g. MOUNJARO),
    # so also match the name exactly as the reporter wrote it ("medicinalproduct").
    return f'(patient.drug.openfda.brand_name:"{name}" OR patient.drug.medicinalproduct:"{name}")'


def fda_adverse_events_by_month(drug_brand_name, start="2018-01-01"):
    """
    Number of adverse-event reports per month mentioning a drug (brand name, e.g. 'OZEMPIC').
    A rising count can mean growing usage OR a growing safety problem: read the reactions too.
    """
    s = start.replace("-", "")
    e = dt.date.today().strftime("%Y%m%d")
    data = get_json(f"{FDA}/drug/event.json", params={
        "search": f'{_drug_q(drug_brand_name)} AND receivedate:[{s} TO {e}]',
        "count": "receivedate"})
    df = pd.DataFrame(data.get("results", []))
    if df.empty:
        return df
    df["time"] = pd.to_datetime(df["time"])
    return df.set_index("time").resample("ME")["count"].sum().rename("reports").reset_index()


def fda_top_reactions(drug_brand_name, limit=20):
    """The most-reported side effects for a drug."""
    data = get_json(f"{FDA}/drug/event.json", params={
        "search": _drug_q(drug_brand_name),
        "count": "patient.reaction.reactionmeddrapt.exact", "limit": limit})
    return pd.DataFrame(data.get("results", [])).rename(columns={"term": "reaction", "count": "reports"})


def fda_recalls(company, kind="drug", limit=100):
    """
    FDA recall/enforcement reports for a company. kind: 'drug', 'device' or 'food'.
    Class I = most serious. Recalls cluster before bigger quality problems (warning letters).
    """
    data = get_json(f"{FDA}/{kind}/enforcement.json", params={
        "search": f'recalling_firm:"{company}"', "limit": limit, "sort": "report_date:desc"})
    rows = [{"date": r.get("report_date"), "class": r.get("classification"), "status": r.get("status"),
             "product": (r.get("product_description") or "")[:200], "reason": (r.get("reason_for_recall") or "")[:300]}
            for r in data.get("results", [])]
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# ClinicalTrials.gov
# ---------------------------------------------------------------------------
def clinical_trials(sponsor=None, condition=None, max_studies=500):
    """
    Trials by sponsor (e.g. 'Eli Lilly') and/or condition (e.g. 'obesity').
    Columns include phase, status, enrollment and the start/completion dates.
    Tip: save this monthly and diff it; changed completion dates = delays.
    """
    params = {"pageSize": 100, "format": "json"}
    if sponsor:
        params["query.spons"] = sponsor
    if condition:
        params["query.cond"] = condition
    rows, token = [], None
    while len(rows) < max_studies:
        if token:
            params["pageToken"] = token
        data = get_json("https://clinicaltrials.gov/api/v2/studies", params=params)
        for st in data.get("studies", []):
            p = st.get("protocolSection", {})
            idm, stat, des = p.get("identificationModule", {}), p.get("statusModule", {}), p.get("designModule", {})
            rows.append({
                "nct_id": idm.get("nctId"),
                "title": idm.get("briefTitle"),
                "sponsor": p.get("sponsorCollaboratorsModule", {}).get("leadSponsor", {}).get("name"),
                "phase": ", ".join(des.get("phases", []) or []),
                "status": stat.get("overallStatus"),
                "enrollment": (des.get("enrollmentInfo") or {}).get("count"),
                "start": (stat.get("startDateStruct") or {}).get("date"),
                "primary_completion": (stat.get("primaryCompletionDateStruct") or {}).get("date"),
                "last_update": (stat.get("lastUpdatePostDateStruct") or {}).get("date"),
                "why_stopped": stat.get("whyStopped"),
            })
        token = data.get("nextPageToken")
        if not token:
            break
    return pd.DataFrame(rows)


# ---------------------------------------------------------------------------
# USAspending.gov (federal contracts)
# ---------------------------------------------------------------------------
USA = "https://api.usaspending.gov/api/v2"
CONTRACTS = ["A", "B", "C", "D"]   # the four award types that are contracts (not grants/loans)


def federal_spending_by_quarter(recipient, start="2018-10-01", end=None):
    """
    Total federal contract dollars to a recipient, per fiscal quarter.
    recipient: company name as the government writes it, e.g. 'PALANTIR'.
    """
    end = end or dt.date.today().isoformat()
    payload = {"group": "quarter", "filters": {
        "recipient_search_text": [recipient], "award_type_codes": CONTRACTS,
        "time_period": [{"start_date": start, "end_date": end}]}}
    data = post_json(f"{USA}/search/spending_over_time/", payload)
    rows = [{"fiscal_year": r["time_period"]["fiscal_year"], "quarter": r["time_period"].get("quarter"),
             "obligated_usd": r.get("aggregated_amount")} for r in data.get("results", [])]
    return pd.DataFrame(rows)


def federal_awards(recipient, start="2023-10-01", end=None, limit=100):
    """The biggest individual contracts to a recipient in a window, with agency and description."""
    end = end or dt.date.today().isoformat()
    payload = {"filters": {"recipient_search_text": [recipient], "award_type_codes": CONTRACTS,
                           "time_period": [{"start_date": start, "end_date": end}]},
               "fields": ["Award ID", "Recipient Name", "Award Amount", "Start Date", "End Date",
                          "Awarding Agency", "Awarding Sub Agency", "Description"],
               "limit": limit, "page": 1, "sort": "Award Amount", "order": "desc"}
    data = post_json(f"{USA}/search/spending_by_award/", payload)
    return pd.DataFrame(data.get("results", [])).drop(columns=["internal_id", "generated_internal_id"], errors="ignore")


# ---------------------------------------------------------------------------
# City open data (building permits and more)
# ---------------------------------------------------------------------------
# A few big-city permit datasets (all on the free 'Socrata' platform). Find more by searching
# "<city> building permits open data"; the dataset id is the xxxx-xxxx code in its URL.
PERMIT_DATASETS = {
    "chicago": ("data.cityofchicago.org", "ydr8-5enu"),
    "nyc": ("data.cityofnewyork.us", "rbx6-tga4"),     # DOB NOW approved permits
    "austin": ("data.austintexas.gov", "3syk-w9eu"),
    "seattle": ("data.seattle.gov", "76t5-zqzr"),
    "la": ("data.lacity.org", "pi9x-tg5x"),
}


def socrata(domain, dataset_id, text=None, where=None, limit=1000, order=None):
    """
    Query any Socrata open-data table. text= does a full-text search across every column
    (e.g. a company name or contractor), where= is a SQL-like filter, e.g. "issue_date > '2024-01-01'".
    """
    params = {"$limit": limit}
    if text:
        params["$q"] = text
    if where:
        params["$where"] = where
    if order:
        params["$order"] = order
    return pd.DataFrame(get_json(f"https://{domain}/resource/{dataset_id}.json", params=params))


def city_permits(city, text, limit=1000):
    """Building permits in a city that mention a company (or address/contractor)."""
    domain, ds = PERMIT_DATASETS[city]
    return socrata(domain, ds, text=text, limit=limit)


if __name__ == "__main__":
    print("FDA: monthly adverse-event reports for MOUNJARO (last 12 months)")
    print(fda_adverse_events_by_month("MOUNJARO", start="2023-01-01").tail(12).to_string(index=False))
    print("\nClinicalTrials.gov: Eli Lilly trials, by status")
    ct = clinical_trials(sponsor="Eli Lilly", max_studies=300)
    print(ct["status"].value_counts().to_string())
    print("\nUSAspending: Palantir federal contract $ by fiscal quarter")
    print(federal_spending_by_quarter("PALANTIR", start="2022-10-01").tail(8).to_string(index=False))
    print("\nChicago building permits mentioning Starbucks")
    p = city_permits("chicago", "Starbucks", limit=200)
    print(len(p), "permits;", "columns:", list(p.columns)[:8])
    save(ct, "lilly_clinical_trials")
