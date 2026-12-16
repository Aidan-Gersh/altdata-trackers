# Korea biologic exports (Samsung Biologics read): 2026-12-15

Monthly Korean exports of biologic drugs from customs data. Bulk (not-in-doses) shipments are the CDMO proxy for Samsung Biologics; finished doses are mostly biosimilars (Celltrion, Samsung Bioepis).

Latest month with data: **Dec 2025** (customs data arrives with a lag).

<!-- why:start -->
> **Why it matters** (what the flags below usually mean, the likely reasons, and what each one means for you. Rule-based and free; edit `why.yaml` to change it.)
>
> **How this data works:** Samsung Biologics makes drugs for other companies in Korea and ships the bulk drug abroad, so Korean customs data on bulk biologic exports is a monthly, near-real-time read on its revenue, weeks before the company reports. Destination shifts show WHICH client is ramping or fading.
>
> - **Bulk (CDMO) exports growing much faster than finished doses**. Over the last 3 months bulk beat finished doses by +83 points. _Likely why:_ (1) a big client's product ramping at Samsung's plants (new contract batches shipped); (2) lumpy timing: one huge shipment in a month; (3) biosimilar makers (Celltrion, Bioepis) slowing, which shrinks finished doses rather than growing bulk. _What it means for you:_ Strong bulk growth means plants are busy now; it says nothing yet about Plant 5's NEW orders. _Check next:_ Look at the destination table; one country jumping from ~0% share is a single client ramp.
> - **One destination's share jumped** (Switzerland, Japan). _Likely why:_ Destination = where the client finishes or sells the drug. Switzerland usually means a Swiss big-pharma client; a new country usually means a new product launch. _What it means for you:_ A share shift is the most specific client clue you can get without the contract list. _Check next:_ Match the country to Samsung's disclosed contract wins (DART contract-win filings in data/LATEST.md).
> - **Data is old**. Latest month: Dec 2025. _Likely why:_ UN Comtrade publishes with a lag of months; Korea Customs is about 6 weeks fresher. _What it means for you:_ Use it to confirm a trend, not to time a quarter. _Check next:_ Add the free KOREA_CUSTOMS_API_KEY secret for fresher numbers.
<!-- why:end -->

| Month | All biologics (3002) | YoY | Bulk / CDMO proxy | YoY | Finished doses | YoY |
|---|---|---|---|---|---|---|
| Dec 2025 | $663M | +43% | $357M | +100% | $185M | +2% |
| Nov 2025 | $738M | +10% | $488M | +95% | $156M | -49% |
| Oct 2025 | $550M | -2% | $306M | +2% | $142M | -11% |
| Sep 2025 | $787M | +38% | $535M | +106% | $160M | -25% |
| Aug 2025 | $554M | -15% | $339M | +28% | $114M | -61% |
| Jul 2025 | $466M | -12% | $237M | +4% | $152M | -29% |

Last 3 months vs a year ago: bulk/CDMO proxy **+58%** ($1,151M), finished doses -25% ($483M).
Gap: +83 points, bulk (CDMO) is outgrowing finished doses: points at Samsung Biologics' plants.

**Where the bulk shipments went** (last 3 months vs a year ago; a big share shift usually means one client's product ramped or stopped):

| Destination | Last 3 months | Share | Year ago | Share then |
|---|---|---|---|---|
| Switzerland | $402M | 35% | $72M | 10% |
| Netherlands | $200M | 17% | $121M | 17% |
| United States | $138M | 12% | $110M | 15% |
| Japan | $90M | 8% | $3M | 0% |
| Belgium | $83M | 7% | $55M | 7% |
| Germany | $16M | 1% | $43M | 6% |
| Ireland | $3M | 0% | $4M | 1% |
| United Kingdom | $2M | 0% | $37M | 5% |

## Run status

15 steps worked, 0 failed.
- Korea Customs (optional): skipped: add the free KOREA_CUSTOMS_API_KEY secret for numbers ~6 weeks sooner
- 207940.KS revenue (Yahoo): skipped: dropped 1 quarter(s) where Yahoo's figure looks wrong (2025Q4)
- US Census (optional): skipped: the US Census now needs a free key; add the CENSUS_API_KEY secret to turn on the fresher US-import read

Sources: UN Comtrade (free preview API), Korea Customs Service (optional key), Yahoo Finance revenue.
