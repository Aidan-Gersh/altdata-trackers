# Management language changes: 2026-12-14

Each row compares a company's newest document with the older one named in its report. Similarity = share of the wording that carried over; 'last time' = the same number for the previous comparison, so a big drop vs. last time is the alert. Tone columns = change in mentions per 10,000 words (hedging up + confident down = management getting nervous). Click the ticker's report for the actual sentences.

<!-- why:start -->
> **Why it matters** (what the flags below usually mean, the likely reasons, and what each one means for you. Rule-based and free; edit `why.yaml` to change it.)
>
> **How this data works:** Companies reuse 80-90% of the wording in each filing. When a section suddenly gets rewritten, or a phrase disappears (like "price increase" or "impact of tariffs"), something in the business changed and lawyers rewrote the disclosure to match. Researchers found big rewrites predict weaker returns ("Lazy Prices").
>
> - **Big rewrite vs last time** (COCO, PODD). _Likely why:_ (1) a real change in the business (new risk, lost customer, new product); (2) a new CFO/GC rewriting style; (3) a new accounting standard forcing new text. _What it means for you:_ Case (1) is the signal. Read what's new, not what's the same. _Check next:_ Open the ticker's language report and read the "new" and "gone" phrases in context.
> - **A phrase disappeared** (COCO, PODD). _Likely why:_ Management stops saying things that are no longer true or no longer flattering (e.g. a price increase that's done, or a headwind that's gone). _What it means for you:_ A dropped tailwind (like "price increase") often means growth from it has ended. _Check next:_ Find the last filing that used the phrase and what number it was attached to.
<!-- why:end -->

| ticker | document | new? | similarity | last time | hedging | negative | confident | loudest change |
|---|---|---|---:|---:|---:|---:|---:|---|
| [COCO](COCO/language/LATEST.md) | 10q_mdna |  | 48.0% | 60.3% | -9.1 | -10.9 | +3.8 | gone: price increase, related party; dropped "impact of tariffs" |
| [PODD](PODD/language/LATEST.md) | press_release |  | 56.8% | 65.5% | -0.1 | -14.1 | -17.4 | new: refinanc; dropped "actual non-rounded figures" |
| [PODD](PODD/language/LATEST.md) | 10q_mdna |  | 47.7% | 48.8% | +10.9 | +18.6 | +6.5 | gone: maturity; dropped "for full year" |
| [COCO](COCO/language/LATEST.md) | press_release |  | 71.4% | 72.0% | -0.2 | -3.6 | -2.2 | new: impairment; gone: price increase, promotional; dropped "lower ocean freight" |
| [PODD](PODD/language/LATEST.md) | 10q_risk |  | 50.0% |  | +0.0 | +0.0 | +0.0 | - |
| [COCO](COCO/language/LATEST.md) | 10q_risk |  | 77.4% |  | +4.2 | +8.0 | -1.1 | new: customer concentration, largest customer; dropped "material weaknesses in" |
