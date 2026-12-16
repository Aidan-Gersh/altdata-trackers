# Earnings call lie detector: 2026-12-15

What executives said on their latest earnings calls, scored for hedging, dodged questions, analysts having to re-ask, and talking points that quietly disappeared, each compared with the **same company's previous 8 calls**. **Shift score** (0-100): how far the call moved toward evasive vs. the company's own history, ranked against every call scored (90 = a bigger shift than 90% of calls, 50 = typical). **Evasive vs all** (0-100): how evasive the call is in absolute terms vs. all companies. **Analyst mood** (0-100, 0 = sourest): how negative the analysts' questions were vs. all calls; in the backtest this was the one measure that predicted the stock over the next 1-3 months (`BACKTEST.md`). A flag means "go read this call", not "they're lying". How it works: `CALLS.md`.

<!-- why:start -->
> **Why it matters** (what the flags below usually mean, the likely reasons, and what each one means for you. Rule-based and free; edit `why.yaml` to change it.)
>
> **How this data works:** When results get worse, executives rarely lie outright; they hedge, dodge questions and drop talking points. Comparing a company with its OWN past calls removes personal style, so a jump in evasiveness is information. Analysts' tone is the other half: sour questions mean the people who know the company best are worried.
>
> **Your backtest:** this tracker's main signal worked: across 2,020 past cases the stocks lagged small caps by 1.5% on average over the next 3 months (right 56% of the time, t-stat 3.3; 2 or more = real).
>
> - **More non-answers than usual** (MITK, KMTS, SWBI, AVAV, CHWY +12 more). _Likely why:_ (1) a specific number management doesn't want to give (margins, a customer, guidance); (2) a deal or legal matter they can't discuss; (3) a new CEO/CFO still finding their feet. _What it means for you:_ Find the exact question they dodged; that topic is usually the next negative surprise. _Check next:_ Open the company's file and read the dodged questions in full.
> - **Analysts re-asking the same question** (NX, UEC, PODD, LUMN, DCH +1 more). _Likely why:_ The first answer didn't answer it. Analysts only re-ask when the topic is central to their model. _What it means for you:_ That topic is the market's main debate; your variant view should take a side on it. _Check next:_ Note which metric they keep asking about and what consensus assumes for it.
> - **Script much rosier than the Q&A** (KMTS, SWBI, BIRK, DLMAF, SFIX +6 more). _Likely why:_ The prepared remarks are written by IR; the Q&A is live. A big gap means the story and the reality diverge. _What it means for you:_ The Q&A version is usually the truer one. _Check next:_ List claims from the script that the Q&A walked back.
> - **Analysts sour** (MITK, KMTS, ORCL, BIRK, OXM +12 more). _Likely why:_ Analysts know the company's numbers best; they get sour when guidance looks unreachable or the story changes. _What it means for you:_ Supports a short or a pass on a long. The stock often keeps drifting because the market under-reacts. _Check next:_ Look at estimate revisions in the following weeks.
<!-- why:end -->

## Biggest shifts toward evasive this week (market-wide, 93 calls in the last 8 days, over $300M market cap)

| # | Company | Call date | Shift score | Evasive vs all | Analyst mood | What changed | Stock since call |
|---|---|---|---|---|---|---|---|
| 1 | [MITK](companies/MITK.md) MITEK SYSTEMS INC | 2026-12-10 | **99** | 55 | 35 | non-answers up (22.2 vs usual 7.0); analyst skepticism up (9.28 vs usual 1.4); management tone in Q&A down (-3.55 vs usual 4.7) | -4.3% (-0.1 vs S&P) |
| 2 | [NX](companies/NX.md) Quanex Building Products COR | 2026-12-11 | **94** | 82 | 54 | analysts re-asking up (7.1 vs usual 0.0); hedging in the script up (9.8 vs usual 7.9); negations in answers up (9.9 vs usual 8.2) | -13.0% (-11.6 vs S&P) |
| 3 | [KMTS](companies/KMTS.md) KESTRA MEDICAL TECHNOLOGIES, | 2026-12-14 | **94** | 54 | 82 | analyst skepticism up (6.28 vs usual 2.1); script much rosier than Q&A up (12.1 vs usual 4.6); non-answers up (15.8 vs usual 7.4) | -14.7% (-13.2 vs S&P) |
| 4 | [SWBI](companies/SWBI.md) SMITH & WESSON BRANDS, INC. | 2026-12-10 | **90** | 56 | 92 | non-answers up (14.3 vs usual 0.0); script much rosier than Q&A up (7.75 vs usual -7.8); extreme-positive words in the script up (1.23 vs usual 0.5) | +14.3% (+18.5 vs S&P) |
| 5 | [AVAV](companies/AVAV.md) AeroVironment Inc | 2026-12-08 | **89** | 56 | 76 | non-answers up (12 vs usual 4.9); extreme-positive words in the script up (2.24 vs usual 0.8); hedging in the script up (5.04 vs usual 3.1) | +32.7% (+36.5 vs S&P) |
| 6 | CHWY Chewy, Inc. | 2026-12-09 | **87** | 66 | 84 | non-answers up (20 vs usual 7.1); answers that miss the question up (46.7 vs usual 17.0); hedging in answers up (18.56 vs usual 11.0) | +31.6% (+35.7 vs S&P) |
| 7 | [UEC](companies/UEC.md) URANIUM ENERGY CORP | 2026-12-10 | **86** | 52 | 6 | analysts re-asking up (6.7 vs usual 0.0); non-answers up (13.3 vs usual 3.2) | -12.3% (-8.0 vs S&P) |
| 8 | [ORCL](companies/ORCL.md) ORACLE CORP | 2026-12-14 | **84** | 58 | 15 | non-answers up (28.6 vs usual 13.5); hedging in answers up (17.33 vs usual 9.3); analyst tone down (-2.56 vs usual 3.5) | +11.9% (+13.5 vs S&P) |
| 9 | BIRK Birkenstock Holding plc | 2026-12-10 | **84** | 49 | 8 | non-answers up (55.6 vs usual 21.7); analyst tone down (-4.13 vs usual 3.8); script much rosier than Q&A up (8.16 vs usual 1.1) | -26.0% (-21.7 vs S&P) |
| 10 | DLMAF Dollarama Inc./ADR | 2026-12-10 | **79** | 54 | 5 | script much rosier than Q&A up (14.61 vs usual 1.2); management tone in Q&A down (-10.97 vs usual 1.2); "as you know / obviously" phrases up (5.48 vs usual 2.9) | -0.4% (+3.9 vs S&P) |
| 11 | SFIX Stitch Fix, Inc. | 2026-12-10 | **78** | 39 | 51 | management tone in Q&A down (1.79 vs usual 8.5); script much rosier than Q&A up (8.55 vs usual 1.4); negations in answers up (3.58 vs usual 2.1) | +36.1% (+40.3 vs S&P) |
| 12 | OXM OXFORD INDUSTRIES INC | 2026-12-09 | **76** | 68 | 35 | analyst skepticism up (7.39 vs usual 3.0); script much rosier than Q&A up (0.94 vs usual -5.4) | +5.3% (+9.5 vs S&P) |
| 13 | NAVN Navan, Inc. | 2026-12-08 | **76** | 40 | 87 | analyst skepticism up (4.13 vs usual 2.2); hedging in the script up (7.77 vs usual 4.1); negations in answers up (7.37 vs usual 6.1) | +8.5% (+12.3 vs S&P) |
| 14 | SUNB Sunbelt Rentals Holdings, In | 2026-12-08 | **68** | 39 | 92 | script much rosier than Q&A up (22.1 vs usual 8.7); non-answers up (11.8 vs usual 7.0) | -4.5% (-0.8 vs S&P) |
| 15 | MOMO Hello Group Inc. | 2026-12-07 | **68** | 21 | 72 | script much rosier than Q&A up (3.03 vs usual -6.6); management tone in Q&A down (-5.05 vs usual 1.8); negations in answers up (5.78 vs usual 4.0) | +1.1% (+5.8 vs S&P) |

## Sourest analyst Q&As this week (the backtested signal)

Calls where the analysts' own questions were most negative. Over 2023-2026 the sourest fifth of calls trailed the S&P 500 by about 4% over the next 3 months vs about 2% for the friendliest fifth (`BACKTEST.md`). Partly the market under-reacting to bad news; worth a look for short ideas.

| Company | Call date | Analyst mood | Shift score | Stock since call |
|---|---|---|---|---|
| WOOF Petco Health & Wellness Comp | 2026-12-08 | **1** | 42 | -40.3% (-36.5 vs S&P) |
| TOL Toll Brothers, Inc. | 2026-12-08 | **2** | 49 | -9.7% (-6.0 vs S&P) |
| ADBE ADOBE INC. | 2026-12-09 | **4** | 36 | -9.3% (-5.1 vs S&P) |
| GIII G III APPAREL GROUP LTD /DE/ | 2026-12-08 | **4** | 17 | -6.8% (-3.0 vs S&P) |
| DLMAF Dollarama Inc./ADR | 2026-12-10 | **5** | 79 | -0.4% (+3.9 vs S&P) |
| [UEC](companies/UEC.md) URANIUM ENERGY CORP | 2026-12-10 | **6** | 86 | -12.3% (-8.0 vs S&P) |
| BIRK Birkenstock Holding plc | 2026-12-10 | **8** | 84 | -26.0% (-21.7 vs S&P) |
| CNM Core & Main, Inc. | 2026-12-08 | **13** | 54 | -1.2% (+2.5 vs S&P) |
| [ORCL](companies/ORCL.md) ORACLE CORP | 2026-12-14 | **15** | 84 | +11.9% (+13.5 vs S&P) |
| MTN VAIL RESORTS INC | 2026-12-09 | **18** | 56 | -5.3% (-1.1 vs S&P) |

## Your watchlist

| Company | Why here | Latest call | Shift score | Evasive vs all | Analyst mood | What changed | Stock since call |
|---|---|---|---|---|---|---|---|
| [COCO](companies/COCO.md) | watchlist | 2026-10-22 | **87** | 68 | 35 | analyst skepticism up (5.12 vs usual 2.1); non-answers up (21.7 vs usual 14.9); script much rosier than Q&A up (12.73 vs usual 8.1) | -8.3% (+1.9 vs S&P) |
| [PODD](companies/PODD.md) | watchlist | 2026-11-04 | **94** | 64 | 45 | analysts re-asking up (7.7 vs usual 1.2); analyst skepticism up (6.29 vs usual 3.7); hedging in answers up (11.05 vs usual 7.5) | -9.2% (-1.2 vs S&P) |

## Idea-screen names: most evasive latest calls (12 of 173 recent screen hits)

Pairs a quantitative screen hit with what management sounded like. A beaten-down name with a high shift score is a short lead; one with a low score (straight answers) is a value lead.

| Company | Why here | Latest call | Shift score | Evasive vs all | Analyst mood | What changed | Stock since call |
|---|---|---|---|---|---|---|---|
| [BKV](companies/BKV.md) | idea screen: Insider buying | 2026-11-05 | **100** | 59 | 48 | non-answers up (6.7 vs usual 0.0); answers that miss the question up (60 vs usual 29.8); analyst skepticism up (2.33 vs usual 1.0) | -42.3% (-32.8 vs S&P) |
| [LUMN](companies/LUMN.md) | idea screen: Insider buying | 2026-11-04 | **100** | 59 | 17 | analysts re-asking up (7.1 vs usual 0.0); non-answers up (28.6 vs usual 11.9); script much rosier than Q&A up (5.88 vs usual -0.7) | -8.9% (-1.0 vs S&P) |
| [DCH](companies/DCH.md) | idea screen: Beaten-down grower | 2026-11-06 | **99** | 58 | 18 | analysts re-asking up (3.7 vs usual 0.0); analyst skepticism up (3.74 vs usual 1.2); management tone in Q&A down (-0.44 vs usual 3.5) | -17.8% (-12.5 vs S&P) |
| [ABTC](companies/ABTC.md) | idea screen: Insider buying | 2026-11-04 | **98** | 71 | 66 | analysts re-asking up (7.7 vs usual 0.0); analyst skepticism up (6.74 vs usual 1.9); "as you know / obviously" phrases up (5.96 vs usual 3.1) | -37.5% (-29.5 vs S&P) |
| [HUBS](companies/HUBS.md) | idea screen: Beaten-down grower | 2026-11-04 | **98** | 35 | 4 | non-answers up (21.4 vs usual 4.6); analyst skepticism up (7.36 vs usual 2.1); analyst tone down (-6.31 vs usual 3.7) | -28.0% (-20.0 vs S&P) |
| [ATEC](companies/ATEC.md) | idea screen: Beaten-down grower | 2026-10-29 | **98** | 60 | 10 | analyst skepticism up (4.95 vs usual 0.9); extreme-positive words in the script up (2.03 vs usual 0.5); management tone in Q&A down (-0.21 vs usual 3.4) | -36.6% (-26.5 vs S&P) |
| [FSBC](companies/FSBC.md) | idea screen: Insider buying | 2026-10-27 | **97** | 75 | 90 | non-answers up (15.4 vs usual 4.4); script much rosier than Q&A up (9.37 vs usual -2.8); hedging in answers up (24 vs usual 18.5) | -15.9% (-6.6 vs S&P) |
| [FIS](companies/FIS.md) | idea screen: Beaten-down grower | 2026-11-04 | **95** | 58 | 1 | non-answers up (41.7 vs usual 11.2); analyst tone down (-9.16 vs usual 0.2); management tone in Q&A down (-3.19 vs usual 3.7) | -39.8% (-31.9 vs S&P) |
| [NX](companies/NX.md) | idea screen: Earnings drop | 2026-12-11 | **94** | 82 | 54 | analysts re-asking up (7.1 vs usual 0.0); hedging in the script up (9.8 vs usual 7.9); negations in answers up (9.9 vs usual 8.2) | -13.0% (-11.6 vs S&P) |
| [OLED](companies/OLED.md) | idea screen: Beaten-down grower | 2026-10-28 | **94** | 52 | 2 | analyst skepticism up (14.22 vs usual 3.8); non-answers up (12.5 vs usual 3.9); answers that miss the question up (62.5 vs usual 43.5) | -19.9% (-10.1 vs S&P) |
| INOD | idea screen: Beaten-down grower | 2026-08-06 | **93** | 62 | 12 | non-answers up (16.7 vs usual 5.9); analyst tone down (-3.1 vs usual 2.5); extreme-positive words in the script up (2.25 vs usual 0.9) | -58.1% (-48.5 vs S&P) |
| [GLPI](companies/GLPI.md) | idea screen: Insider buying | 2026-10-30 | **92** | 71 | 24 | analyst skepticism up (4.55 vs usual 2.4); answers that miss the question up (58.6 vs usual 44.5); analyst tone down (-1.14 vs usual 1.1) | -4.3% (+5.5 vs S&P) |

## Most evasive answers of the week

The single answers that scored worst on refusing, "too early to say", pushing to later, ignoring the question's words, or making the analyst re-ask.

### NX Quanex Building Products CORP, FY2026 Q4 call

**Julio Romero:** Thanks for the color and the commentary despite the limited visibility that you guys have. Wanted to stay on that topic of the volume decline in 2027, and I know we mentioned the Ducker number of down 3%, 4% year-over-year. Can you maybe help us better understand the magnitude of the expected 80/20 benefits in the Hardware Solutions segment under ...

**George Wilson:** We're really early in the implementation. What I would anticipate to see as a result of that, as we go through the SKU rationalization, SKU analysis, we may lose some volume from a pure volume aspect, but you might see opportunities where if a customer has decided that they want to continue to bring that part, then obviously the pricing gets adjusted. I think you could potentially see some negative impact on volume, but potentially offset by ...

_Flagged because: "can't say" ("too early to tell"); answer barely uses the question's words (10% overlap); heavy hedging (39 per 1k words); the analyst had to re-ask._

### BIRK Birkenstock Holding plc, FY2026 Q4 call

**Laurent Vasilescu:** Good morning. Thank you very much for taking my question. Could you possibly quantify how big the Boston is in the U.S. and globally, either in euros or percentage terms? And how many percentage points is the Boston reset in the U.S. impacting the guide for the U.S. to be flat? And is there a risk that the Boston reset that is happening in the ...

**Oliver Reichert:** Hey, Laurent. It's Oliver. Thank you for the question. We don't break out sales or inventory by style, but what I can tell you is that the Boston Taupe share of our U.S. business is higher than in the other markets, and that is what we are addressing here. Together with our wholesale partners, we are proactively managing distribution of the Boston across our U.S. channels. We're doing this through how much we can ship, not by broadly discounting ...

_Flagged because: refused ("We don't break out"); pushed to later ("at our Capital Markets Day"); answer barely uses the question's words (14% overlap)._

### AVAV AeroVironment Inc, FY2027 Q2 call

**Andre Madrid:** Wanted to circle back to the shutdown topic. I know you mentioned that the guide assumes no shutdown through the end of the year, and you said that there's, Wahid, you said there's a limited possibility of there being a shutdown. But I think the record shutdown that we saw just late last year is not too distant of a memory. So I'm just trying to ...

**Wahid Nawabi:** Andre, so look, we feel very confident about our sort of raised guidance for this quarter. We're with a 100% visibility. We have all the contracts and awards that we need to execute this year to be able to achieve our outcome. We don't expect a shutdown, and so there's an assumption that there's not going to be a shutdown in our guidance today. I'm not going to speculate on exactly what could happen because there's a variety of different ranges ...

_Flagged because: refused ("I'm not going to speculate"); answer barely uses the question's words (17% overlap); heavy hedging (32 per 1k words)._

### CASY CASEYS GENERAL STORES INC, FY2027 Q2 call

**Pedro Gil:** Hi. Good morning. Thank you for taking my question. Nice quarter. I'd like to ask you about the full-year guidance and the implied second half outlook, if I could. It looks like you are guiding to a re-acceleration in EBITDA growth in the second half relative to the second fiscal quarter. I'd like to ask you how you'd parse this out, how much of ...

**Stephen Bramlage:** Yeah. Hey, good morning, Pedro. This is Steve. I'll address that. We did obviously update our guidance for the year. We don't, as a matter of course, give specific quarterly guidance within that. For sure, we've had a good start to the year, and that's definitely reflective in the updated range. We're cognizant also of a good start in the month of November, just given the CPG experience that we've had. That certainly would factor into that ...

_Flagged because: refused ("we don't give"); answer barely uses the question's words (4% overlap); leans on "as you know / obviously"._

### UNFI UNITED NATURAL FOODS INC, FY2027 Q1 call

**Scott Mushkin:** That's perfect. Thanks for that, Sandy. That was good clarity. I know we talked about this before, but maybe just a little refresher with your debt levels coming down, probably a good segue from the last question. Talk about the priorities for cash. I mean, you guys have been acquisitive, I guess, way back in the history. How should we think about ...

**Alfredo Luchini / Sandy Douglas:** Yeah. Thank you, Scott. Alfredo here. Let me start by reiterating. As you know, we ended fiscal 2026 at 2.2 times net leverage, and then in Q1, we were able to reduce that down further to 2.1x, and we expect to continue to reduce that ratio to below two times by the end of fiscal 2027, as per our guidance. Capital allocation priorities within that, I would say, remain unchanged. We continue to focus on deleveraging, fund high return and high ...

_Flagged because: refused ("not ready to share"); answer barely uses the question's words (18% overlap); leans on "as you know / obviously"._

### ASO Academy Sports & Outdoors, Inc., FY2027 Q3 call

**Pedro Gil:** Good morning. This is Pedro Gil on for Simeon. I'd like to ask you about the fourth quarter outlook, if I could. Could you give us a little bit more color about how you're thinking about the holidays? The guidance implies a relatively wide range of outcomes for the comp. It sounds like you're running somewhere around the up 1% comps quarter to ...

**Steve Lawrence:** Yeah, I'd start with, in the prepared remarks, we shared that our comps are running up mid-single digits through the first five weeks, which would be through last week. Don't know where you got the 1%, but it's mid-single digits we're running quarter to date. I'd say we're excited about the trends we're seeing.

_Flagged because: answer barely uses the question's words (14% overlap); the analyst had to re-ask._

## Talking points that disappeared (your names + top flags)

- **PODD:** stopped saying "manufacturing expansion plans", "meaningful margin expansion", "to expand access", "demand for omnipod"
- **COCO:** stopped saying "confident that coconut", "strong net income", "strong performance in", "to deliver strong"
- **UEC:** stopped saying "a cash cost", "and south texas", "new production areas", "refining conversion corp"
- **BKV:** stopped saying "carbon capture business", "power and carbon", "tons per annum", "jv adjusted ebitda"
- **LUMN:** stopped saying "segment revenue declined", "cash flow guidance", "we reported strong", "declines in nurture"
- **GLXY:** stopped saying "could differ materially", "may include forward-looking", "adjusted gross loss", "capital and liquidity"
- **ABTC:** stopped saying "price of bitcoin"
- **SF:** stopped saying "driver exceeding expectations", "pipeline remains robust", "record total client", "investment banking and"

## Notes

- Source: free open transcript dataset (defeatbeta on Hugging Face), last refreshed 2026-12-15T05:55:27Z. Calls usually appear 1 to 3 days after they happen.
- Research basis: Larcker & Zakolyukina (2012) deceptive-call word patterns; Gow, Larcker & Zakolyukina (2021) non-answers. Details and caveats in `CALLS.md`.
- Full numbers for every call: `data/calls/scores.csv`. Run log: `data/calls/run_log.csv`.
