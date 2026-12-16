# Alt-data watch report, 2026-12-14

19 of 20 checks passed. Failed: PODD/jobs

<!-- why:start -->
> **Why it matters** (what the flags below usually mean, the likely reasons, and what each one means for you. Rule-based and free; edit `why.yaml` to change it.)
>
> **How this data works:** Alt data works when it measures the thing the next earnings report will measure, but weeks earlier: app ratings and Reddit complaints lead churn, search interest leads new starts, FDA complaints lead recalls and warning letters. A single week is noise; what matters is a move that persists 3-4 weeks AND lines up with your thesis's key variable.
>
> - **Lots of one-star app reviews** (PODD). 5 new reviews this week, 60% one-star. _Likely why:_ (1) people mostly review when angry, so one-star share runs high for every medical app; (2) an app or firmware update broke something (check whether the reviews name the same bug); (3) a real product problem (pod failures, adhesion, connectivity) that also shows up in FDA complaints; (4) a small sample: under ~20 reviews a week, one bad day swings it. _What it means for you:_ Only matters if it persists and names the same problem: that is early churn. One noisy week with a handful of reviews means nothing. _Check next:_ Read the newest reviews in data/PODD/ (what do they blame?), compare with last month's one-star share, and look for the same complaint in the FDA device report counts.
> - **Reddit talk about switching** (diabetes_t1). r/diabetes_t1: 10 posts mention switching out of 192. _Likely why:_ (1) a rival launch or insurance change pushes people to compare pumps; (2) a bad product batch or update; (3) normal churn chatter (new users asking "should I switch?"). _What it means for you:_ Switching talk is the closest free read on share shifts, but direction matters: switching TO Omnipod is bullish, switching AWAY is bearish. A count alone doesn't say which. _Check next:_ Open the posts and code each one "to" or "away from", the same way you coded exits for the pitch.
> - **FDA complaints fell sharply** (OMNIPOD DASH). OMNIPOD DASH: -58.1% vs a year ago. _Likely why:_ Usually the product is being phased out (users moving to the newer version), not getting safer; also possible: reports for the month are still being filed (the latest month fills in late). _What it means for you:_ A falling count on an OLD product plus a rising count on the NEW one is simply a migration. _Check next:_ Check whether the newer product's count rose by a similar amount.
> - **Other companies' filings mention a phrase** (BIOSECURE Act). "BIOSECURE Act": 18 filings in 30 days. _Likely why:_ Other companies name a supplier, customer, partner or law when it affects them; a burst usually means a new law (BIOSECURE), a new partnership, or a customer switching suppliers. _What it means for you:_ These are other companies telling you, in legally reviewed language, how something affects them. _Check next:_ Open the "not seen before" filings first; the context sentence says whether it's a win or a loss.
> - **Watchlist check failed** (PODD). _Likely why:_ Usually the website blocked GitHub's shared computers (Workday, Google Trends) or a free API hit its limit; it's not a signal about the company. _What it means for you:_ That piece of the picture is missing this week; the rest still ran. _Check next:_ The run status line says which; jobs for PODD can be run from your Mac with python hiring_pricing.py.
<!-- why:end -->

## PODD

- jobs: FAILED this run (RuntimeError: Workday answered 429: <!DOCTYPE html>
<html>

<head>
    <style>
        body {
            text-align: center;
            margin: 0;
 )
- App Store (Omnipod 5 App): 3.52 stars, 2,061 ratings, category rank None (last run: 3.52 stars, ratings +0.0%, rank nan)
- App reviews: 400 new saved
- App reviews last 7 days: 5, avg 1.60 stars, 60% one-star
- Wikipedia 'Insulet': 13 views last 7 days (+85.7% vs prior week)
- Wikipedia 'Tandem Diabetes Care': 87 views last 7 days (-17.1% vs prior week)
- Google Trends latest week (0-100 scale, this pull): Omnipod 43, Tandem t:slim 2, Medtronic MiniMed 16
- Reddit r/Omnipod: 25 posts last 7 days; mentions: 'omnipod' 12, 'mobi' 1, 'pod failure' 1, 'switch' 3
- Reddit r/diabetes_t1: 192 posts last 7 days; mentions: 'omnipod' 12, 'tandem' 2, 'mobi' 2, 'insurance' 6, 'pharmacy' 1, 'switch' 10
- Reddit r/Type1Diabetes: no posts returned (archive may be lagging)
- New SEC filings: none
- SEC mentions of "Omnipod" by other filers: 0 filings in last 30 days, 0 not seen before
- SEC mentions of "Insulet" by other filers: 2 filings in last 30 days, 0 not seen before (e.g. BOSTON SCIENTIFIC CORP, Atrium Therapeutics, Inc.)
- XBRL line items: no new quarters
- FDA device OMNIPOD 5: 7,097 adverse-event reports in 2026-10 (+3.2% YoY)
- FDA device OMNIPOD DASH: 367 adverse-event reports in 2026-10 (-58.1% YoY)
- FDA recalls (Insulet): 0 new
- Clinical trials: 32 studies saved (first snapshot)

## 207940.KS

- Wikipedia 'Samsung Biologics': 303 views last 7 days (-13.9% vs prior week)
- Google Trends latest week (0-100 scale, this pull): Samsung Biologics 0, Lonza 13, WuXi Biologics 0
- SEC mentions of "Samsung Biologics" by other filers: 1 filings in last 30 days, 0 not seen before (e.g. RAPID MICRO BIOSYSTEMS, INC.)
- SEC mentions of "BIOSECURE Act" by other filers: 18 filings in last 30 days, 0 not seen before (e.g. Jasper Therapeutics, Inc., TREELINE BIOSCIENCES, INC., Lycia Therapeutics, Inc., Azenta, Inc., Rainier Acquisition Corp)
- New DART filings: none
- DART contract-win filings in saved window: 2 (latest 2026-11-03)
- DART financials skipped (add the DART_API_KEY secret to turn on quarterly line items)
- Page https://samsungbiologics.com/media/company-news: unchanged

## COCO

- Jobs: 14 open (first snapshot)
- Wikipedia 'Vita Coco': 311 views last 7 days (-8.8% vs prior week)
- Wikipedia 'Coconut water': 1,130 views last 7 days (-5.5% vs prior week)
- Google Trends latest week (0-100 scale, this pull): Vita Coco 5, coconut water 63, Harmless Harvest 3
- Reddit r/Costco: 250 posts last 7 days
- New SEC filings: none
- SEC mentions of "Vita Coco" by other filers: 0 filings in last 30 days, 0 not seen before
- XBRL line items: no new quarters
- FDA recalls (Vita Coco): none on file
