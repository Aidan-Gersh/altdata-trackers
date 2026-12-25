# Retail prices and stock-outs (plain-English guide)

**What it answers:** Is a brand raising prices (pricing power), discounting more (demand or
inventory trouble), or running out of stock (supply trouble), and is it the brand or the whole
category? Every day, for 22 brand online stores (13 owned by public companies, 9 private peers).

**Where to read it:** `data/retail_prices/LATEST.md` (also on Pitch HQ and in the Monday email).
The top section, "What moved", lists only things that crossed a threshold; each comes with a
"Why it matters" note (likely reasons, what it means for you, what to check next).

## How it works (no Claude credits, no keys needed for the brand stores)

Every morning at 6:40 AM Michigan time a free GitHub Actions job (`retail_watch.py`) reads each
store's public product list:
- **Shopify stores** publish `<site>/products.json`: every product, its price, its "was" price and
  whether it's sold out. Most consumer brands run on Shopify.
- **WooCommerce stores** publish the same thing at `/wp-json/wc/store/v1/products`.
- **Any other site:** it takes a fixed sample of 40 product pages from the site's sitemap (or the
  pages you list under `urls:`) and reads the price data the page gives Google Shopping (schema.org).
  These pages show price and sold-out but not the "was" price, so their markdown columns say n/a.

It compares today with yesterday and saves every change in `changes.csv`: list price up/down,
markdown start/end, sold out, back in stock, new item, removed item. `daily_summary.csv` keeps one
row per store per day.

**Being polite:** it reads each site's robots.txt first and skips anything it disallows, waits at
least a second between requests, and sends an honest name tag (never pretends to be a browser).
Amazon, Walmart, Target, Costco and other retailers whose terms ban robots are never scraped; the
Kroger and Best Buy are left out because their API rules ban saving a price history (see below).

## How to read the scoreboard

| Column | Meaning |
|---|---|
| Core items | Products counted (merch, gift cards, add-ons left out; set in `retail.yaml`) |
| Marked down | Share of items showing a "was $X" price |
| Avg markdown | How deep those markdowns are |
| Sold out | Share of items you can't buy today |
| List price, 30d | Change in the REGULAR price of the same items over 30 days. Up = pricing power |
| Price paid, 30d | Change in what a shopper actually pays (after markdowns). Down = more promotion |
| Markdowns vs 7d ago | Points change in the markdown share in a week |

The two price columns only compare the **same items** on both dates, so launching an expensive new
product doesn't look like a price increase.

**Forensic tells to look for**
- List price up AND price paid flat or down: the increase didn't stick; it's being given back in promotions.
- Markdowns rising at your company while private peers in the same group are flat: company problem, not the season.
- "Was" prices above what the item sold for the day before: cosmetic discounts.
- Long sold-outs on core items + falling import volume (customs tracker): a supply problem, not demand.
- Items removed in bulk: a range cut, often announced later as "SKU rationalization".

**Older history:** the first time it sees a Shopify store it also asks the Wayback Machine for saved
copies of that store's product list (last 3 years). On Dec 16 it found none for the first stores
checked (the Archive rarely saves these lists), so in practice history starts on Dec 16, 2026 and
builds every day.

## Kroger and Best Buy: off on purpose (no keys needed)

Checked Dec 2026. Both offer free keys, but their rules ban what this tracker does, which is save
a daily price history in a public repo:
- [Kroger](https://developer.kroger.com/terms), section 5e: no building databases or permanent copies.
- [Best Buy](https://developer.bestbuy.com/legal): nothing stored for more than 72 hours, no redistributing.

For a pitch, check a few shelf prices by hand on kroger.com or in a store and note the date.

## Change what it tracks (`retail.yaml`)

- Add a brand: one line under `stores:` with its site, the ticker that owns it (or `private` for a
  peer) and a `group:` so it's compared with the right peers.
- Change what counts as "notable" under `thresholds:`.

## Limits (read before quoting a number)
- A brand's own store is a small share of sales for most consumer brands (Vita Coco sells mostly
  through retailers). Use it for DIRECTION and timing, and confirm at Kroger before leaning on it.
- Sales events (Black Friday, end of season) move everyone; always compare with the private peers
  and with the same weeks last year.
- Shopify's "available" flag means "can be ordered online now", not shelf stock.
