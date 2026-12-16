# Government contracts and patents data (written by contracts_patents_watch.py, every Monday)

- `LATEST.md`: this week's summary. `<TICKER>.md`: full detail for one company.
- `awards.csv`: ticker, award_id, recipient, amount, agency, sub_agency, start, end, description, link,
  first_seen, last_seen (contracts with activity in the 120 days before each run).
- `subawards.csv`: subcontracts where the company is the sub (prime = who gives it work).
- `obligations.csv`: contract $ per federal fiscal quarter (FY starts Oct 1), latest snapshot.
- `patents.csv`: application, title, applicant, filed, published, granted, patent_no, status, cpc, first_seen.
- `patent_counts.csv`: applications filed / patents granted per calendar year.
- Names searched are set in contracts_patents.yaml. One-off: Actions > Contracts and patents > Run workflow.
