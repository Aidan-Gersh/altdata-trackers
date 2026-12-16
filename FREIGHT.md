# Freight and trucking tracker (plain-English guide)

**What it answers:** Is the US trucking market getting tighter (carriers leaving, rates rising) or
looser? Which public carriers are driving more or less, and whose trucks are in worse repair? Do
the trucking stocks agree with the data? Useful for any trucking, logistics, retail/consumer
(freight costs) or industrial pitch, and for trucking restructuring cases.

**Where to read it:** `data/freight/LATEST.md` (also on Pitch HQ under "Markets and calendar" and
in the Monday email). History: `data/freight/weekly.csv` (every series, every week) and
`data/freight/carriers.csv` (each public carrier's registered fleet, one snapshot per run).

**How it works:** Every Monday at 12:50 UTC (7:50 AM Michigan) a free GitHub Actions job
(`freight_watch.py`) asks data.transportation.gov for FMCSA's daily files, FRED for the freight
indexes and Yahoo for prices. No keys, no Claude credits. To change what it tracks, edit
`freight.yaml` (carriers and their DOT numbers, FRED series, stock groups).

## The sections, and how to read them

1. **Cycle read.** A simple score: of 7 signals, how many say capacity is tightening. 70%+ =
   TIGHTENING, 40-70% = TURNING, under 40% = LOOSE. The "stocks vs data mismatch" line is the most
   pitchable thing on the page.
2. **Carrier capacity.** New for-hire authorities (entrants), exit notices (insurance lapsed),
   authorities that actually ended, liability insurance cancelled, broker entries/exits, FMCSA
   shut-down orders and English-proficiency out-of-service violations. Most exit notices get fixed
   within 30 days, so "actually ended" is the real exit count; notices are the stress gauge.
3. **Road activity.** All roadside inspections, trucks put out of service per 100 inspections, crashes.
4. **Public carriers.** Inspections of each carrier's trucks over 13 weeks vs a year ago (more
   inspections = more trucks driving), its share of all US inspections (rough market share), its
   out-of-service rate (maintenance), and its registered trucks and drivers.
5. **Freight indexes** and **trucking stocks vs the S&P**.

## Things to know (gotchas)

- **FMCSA changed systems on 18 May 2026** ("Motus"). The old authority file stopped on 20 May
  2026 and revocations are now called "involuntary suspensions". The tracker stitches the old and
  new files, and until mid-2027 compares the last 13 weeks with the 13 weeks before (not a year
  ago) for those series, because the old and new record-keeping don't match. It says so in the report.
- **Lags:** inspections take ~2 weeks to be uploaded, crashes ~2 months, English-proficiency
  violations ~6 weeks; the tracker only counts weeks old enough to be complete.
- **Inspections are not a perfect activity measure:** they also move with police staffing,
  enforcement blitz weeks and which states a carrier drives through. Trust big, persistent moves.
- **DOT numbers:** a carrier can run several DOT numbers (Knight-Swift has Swift, Knight and US
  Xpress). Add or fix them in `freight.yaml`; look them up at safer.fmcsa.dot.gov.

**Sources:** FMCSA open data on data.transportation.gov (Motus AuthHist, Motus RevokeSuspend,
Motus InsHist, legacy AuthHist, Company Census, Out of Service Orders, Vehicle Inspection File,
Crash File, SMS violations); FRED; Yahoo Finance.
