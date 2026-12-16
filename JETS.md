# Corporate jet tracker (plain-English guide)

**What it answers:** Where company-owned jets flew, and whether one company's jet keeps landing
near ANOTHER company's headquarters. That is a classic early M&A tell: Occidental's jet was seen in
Omaha the day before Berkshire's $10B investment (April 2019), then in Paris just before its asset
sale to Total. It is also the exception, not the rule, so this tracker ranks leads instead of
shouting about every landing.

**Where to read it:** `data/jets/LATEST.md` (also on Pitch HQ and in the Monday email).
History: `data/jets/flights/YYYY-MM.csv` (one row per flight: owner company, plane, from, to, times).
`data/jets/owners_seen.csv` lists every FAA owner name matched to each ticker, so you can spot a
wrong match. `data/jets/companies.csv` lists every company followed and its HQ map spot.

**How it works (daily, free, no keys, no Claude credits):**
1. **Who to follow.** Every S&P 500 company (free list with HQ cities) plus the extras in
   `jets.yaml` (your watchlist names, rivals). Airlines, air freight and plane makers are skipped
   (their planes fly for work, not deals).
2. **Flight data.** adsb.lol, a free volunteer flight-tracking network, posts every day's full
   flight paths for every plane it heard as a download on GitHub (~1.6 GB a day, open licence).
   The tracker reads it as a stream (nothing big is saved) and keeps only planes whose
   **registered owner** (from the FAA registry, carried in each plane's file) matches one of the
   companies, e.g. "APPLE INC" or "PEPSICO AVIATION LLC".
3. **Flights.** It cuts each plane's day into flights and finds the airport at each end.
4. **Signals.**
   - **Deal trips:** landing within 15 miles of another company's HQ, away from the plane's home
     base, at a place with at most 3 HQs nearby (so it points at a specific company).
   - **Repeat visits** (2+ different days in 30) and **first-ever visits** rank highest.
   - **Busy hubs** (New York, Chicago, Bay Area: dozens of HQs nearby) are listed separately.
   - **Trips abroad** and **companies flying 2.5x their normal pace** (roadshow or diligence).
5. **Why it matters** box from `why.yaml`: likely reasons ranked, what it means for you, what to check.

## Privacy rules (built in, keep them)

- Only planes registered to a **company** on the list. Private individuals are never matched.
- Planes on the FAA's privacy programs are skipped: **LADD** (owner asked that the plane not be
  shown) and **PIA** (temporary anonymous address).
- Planes held through bank trustees, lessors or fractional programs (NetJets, Flexjet) are skipped:
  the real user can't be known and is often a private person.
- No people are named. The report says "Apple's jet", never who was on board.

## Limits (say these if a judge asks)

- Careful CEOs fly charter or NetJets, or meet somewhere neutral: invisible here.
- Many companies own jets through trusts or oddly named LLCs. Add those names under `aliases`
  in `jets.yaml` when you find them (e.g. in an FAA registry search by N-number).
- Receivers are run by volunteers: coverage is great over the US and Europe, thin over oceans and
  remote areas, so some flights end in "signal lost".
- A landing near an HQ can be a customer, a supplier, a shared board member, a conference or a
  vacation. Check those first (see the "Check next" line in the why box).
- "First time there?" needs 2+ weeks of history; the column says "too early to tell" until then.

## Change what it tracks

Edit `jets.yaml`:
- `extra_companies`: add a non-S&P company (ticker, name, FAA owner names, HQ city/state or lat/lon).
- `aliases`: extra FAA owner names for an S&P company.
- `skip_owner_words`: words that mark an owner name to ignore (wrong matches go here).
- `radius_miles`, `specific_max_hqs`, `report_days`: how "near" and how "specific".

**Backfill:** Actions > **Corporate jet tracker** > **Run workflow** > days = 14 fetches the last
two weeks in one go (about 2 minutes per day).

Sources: adsb.lol open data (github.com/adsblol/globe_history_2026, ODbL 1.0); FAA owner names as
carried in that data; S&P 500 list (github.com/datasets/s-and-p-500-companies); OurAirports
(public domain); US city locations (kelvins/US-Cities-Database); SEC company names.
