# Hiring + pricing page tracker

**What it answers:** is a company hiring or freezing, where is it adding people, and is it
quietly changing prices or discounting?

**Where to read it:** `data/hiring_pricing/LATEST.md` (also in the Monday email).
Runs every Monday at 12:50 UTC (7:50 AM Michigan) via `hiring_pricing.py`.

## Hiring
For each company with a `jobs:` line in `watchlist.yaml` (or `extra_jobs:` in
`hiring_pricing.yaml`) it counts open postings on the company's careers site and compares with
4 and 12 weeks ago: total, new vs removed postings, department mix, and title keywords.
It flags a **possible hiring freeze** when openings fall 25%+ below their recent high.

Works for careers sites on Greenhouse, Lever and Ashby (free public feeds). **Workday** sites
(Insulet uses one) block GitHub's computers; the tracker tries once, politely, and says so
rather than disguising itself. Running `python hiring_pricing.py` on your Mac fills it in.

## Online store prices (Shopify)
Many consumer brands run their store on Shopify, which publishes a product list at
`<site>/products.json`. Each week it saves every product's price, "was" price (discount) and
sold-out flag (`store_prices.csv`) and reports price changes, new/removed products, % on
discount and % sold out. Rising discounts = weak demand; price increases = pricing power;
lots of sold-outs = supply problems or a product being dropped. Vita Coco is set up.

## Pricing and info pages
Any web page listed under `pages:` (here or in the watchlist). It saves the text, pulls every $
price, and when the page changes shows the sentences **added and removed**. On the first run it
reads old copies from the Wayback Machine for price history (`wayback/<page>.csv`).

## Changing what it covers
Edit `hiring_pricing.yaml`.
