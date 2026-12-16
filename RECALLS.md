# Product recalls and safety tracker (recall_watch.py)

Every Monday at 6:25 AM Michigan time, free on GitHub's computers (no Claude credits, no keys).
Report: `data/recalls/LATEST.md` (also in the Monday digest and on Pitch HQ, "Pitch ideas" shelf).

## What it reads

| Feed | What's in it | Why it's useful |
|---|---|---|
| CPSC (saferproducts.gov) | Consumer product recalls: units, injuries, deaths, price, where it was sold | Size and harm in one place; the "Sold at" line shows which retailers keep selling recalled goods |
| NHTSA recalls (data.transportation.gov) | Every car, truck, RV, tire and car seat recall: vehicles affected, component, the fix | "No fix yet" and "repeat recall" are in the text; units x a cost per vehicle gives a cost guess |
| NHTSA defect probes (static.nhtsa.gov) | Investigations NHTSA opens BEFORE a recall | An Engineering Analysis (escalated probe) usually ends in a recall, so it is an early warning |
| USDA FSIS | Meat, poultry and egg recalls, with pounds and risk class | Food plant problems (Listeria) often mean a plant shutdown |
| FDA enforcement report (api.fda.gov) | Food, drug and medical device recalls with Class I/II/III | Class I = could cause serious harm or death |
| FDA recall press releases (RSS) | Company announcements | Days or weeks before the weekly enforcement report |

## What the report shows

1. **Your names and their peers**: watchlist + the `focus` list in `recalls.yaml`, plus **keyword hits**
   (any recall mentioning "Omnipod", "coconut water" and so on, even at a private company).
2. **Listed companies with new recalls**: recalls in the last 90 days vs the same 90 days last year, units,
   a **rough cost guess** and that cost as a % of yearly EBITDA, and how the stock moved vs the S&P 500
   since the recall. Signs: Serious, Deaths reported, Repeat recall, No fix available yet, NHTSA probe open,
   Recall surge, Material cost, Stock hasn't reacted, Over-the-air fix (cheap), Your name.
3. **Biggest new recalls this week**, public or private (a private firm's recall can be a rival's gain or a
   category scare).
4. **Car safety probes**: open probes at listed makers (PE -> EA -> recall).
5. **Repeat recalls**: the first fix didn't work.
6. **Retailers selling recalled products**: Amazon, Temu, Walmart and so on (CPSC ruled in 2024 that Amazon is
   a legally responsible distributor for third-party sellers' products).
7. **Recall trends**: recalls and hazards (Listeria, lithium batteries, air bags...) vs a year ago.

## How to read the cost guess

It is units x a rough cost per unit (`cost:` in `recalls.yaml`): $1,500 per car for engines, transmissions and
batteries, $500 for air bags/brakes/steering, $300 otherwise, $10 for an over-the-air software fix; CPSC
products: price x 30% of buyers sending it back; USDA: $6 per pound. It is an order of magnitude, not a
forecast. The real number is in the next 10-Q's **warranty reserve** note: check it before you pitch it.

## Changing what it follows

Edit `recalls.yaml`: `focus` (tickers), `keywords` (words to find anywhere), `aliases` (brand or subsidiary
-> ticker, e.g. Coleman -> NWL), `not_public` (false matches), `retailers`, `cost`.
The WARN tracker's `warn.yaml` aliases are used too.

## Files

- `data/recalls/LATEST.md`: the report. `recalls.csv`: every recall, 2 years, with `first_seen`.
- `probes.csv`: NHTSA probes. `companies_90d.csv`: the company table.
- Test without internet: `python examples/test_recalls.py` (uses real Dec 2026 recalls saved in
  `examples/fixtures/recalls_sample.json`; two entries are marked TEST SAMPLE).

## Known gaps

- Not every recall names a listed parent (many CPSC recalls are Chinese Amazon sellers). Add brands to `aliases`.
- Foreign carmakers without US shares (Mazda, BMW, Mercedes, Hyundai) show up unmatched; they still matter as
  rivals or for suppliers.
- openFDA works without a key; if it ever answers 403, add the free `OPENFDA_API_KEY` secret (the same one the
  FDA device complaints tracker uses).
