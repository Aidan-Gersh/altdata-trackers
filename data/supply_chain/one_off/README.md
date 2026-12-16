# Supply chain data (written by supply_chain_watch.py, every Monday)

- `LATEST.md`: this week's summary. `<TICKER>.md`: the full map for one company.
- `relationships.csv`: ticker_of (company mapped), relation (customer/supplier/competitor/partner),
  name, ticker (the counterparty's, blank if unlisted), sentences, evidence, form, filed, accession, url.
- `concentration.csv`: ticker_of, source (xbrl = tagged by the company, text = '% of sales' sentence),
  who, benchmark (revenue / receivables / purchases), kind, period_end, months, pct, usd, filed, url.
- `named_by.csv`: weekly snapshot (run_date) of other filers mentioning each company (phrase searched).
- Add companies: watchlist.yaml, or extra_tickers in supplychain.yaml. One-off: Actions > Supply chain map >
  Run workflow > type tickers.
