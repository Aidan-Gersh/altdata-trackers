# Korea biologic exports tracker (Samsung Biologics read)

**What it answers:** is Korea shipping more contract-made antibody drugs (Samsung Biologics'
business), before the company reports its quarter?

**Where to read it:** `data/korea_exports/LATEST.md` (also in the Monday email).

## How it works, in plain words
Every export is declared to customs under a product code (HS code). Biologic drugs are HS 3002.
Inside it, the split that matters:

| Code | What it is | Who it mostly reflects |
|---|---|---|
| 300213 / 300214 | Bulk drug substance, not in doses | CDMOs like **Samsung Biologics** |
| 300215 | Finished doses (vials, pens) | Biosimilars: Celltrion, Samsung Bioepis |

Samsung Biologics and Celltrion are both in Incheon, so the national total mixes them. The
bulk-vs-finished split is our way to separate them. It's a proxy, not an exact match: say so.

Every Monday at 12:35 UTC GitHub runs `korea_exports.py`, which pulls:
1. **Korea's own export numbers** by month, product code and destination, from UN Comtrade
   (free, no key). Very complete but slow: Korea's monthly data shows up there months late.
2. **US imports from Korea** from the US Census (free, no key), about 5 weeks after month-end.
   Only the US-bound slice, but the freshest free read.
3. **Samsung Biologics' quarterly revenue** (Yahoo Finance) to check the proxy tracks the company.
4. Optional, if you add the `KOREA_CUSTOMS_API_KEY` secret (free, from data.go.kr): Korea Customs'
   own numbers, about 2 weeks after month-end. Skipped without it.

## What to look for
- Bulk growing much faster than finished doses = CDMO demand (Samsung Biologics' plants).
- **Destination shifts.** A country's share jumping (e.g. Switzerland) usually means one big
  client's product ramped; one falling can mean a contract ended or moved. Cross-check with
  Samsung Biologics' DART contract filings (`data/207940.KS/dart_filings.csv`).
- Monthly numbers are lumpy (one batch can be $100M+). Use the 3-month lines.

## Changing what it covers
Edit `korea_exports.yaml` (codes, destination countries, company ticker).
