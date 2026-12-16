# Docket reader: who is fighting whom

**What it is:** a free robot (GitHub Actions, no Claude credits, no AI) that reads the court
paperwork for every live war room case and writes up the fight: who the creditor groups are, which
side each one is on, what they objected to, the DIP terms, how each class voted on the plan. This is
the material restructuring interviewers want you to talk about.

**Where to look:**
- Each case file in `data/warroom/cases/` now has a section **"Court docket: who is fighting whom"**.
- **Pitch HQ**: open a case; the new "Court docket" panel sits under the cap-stack slider. Green
  chips are parties with the company, coral chips are parties pushing back. Board cards show
  "N court fights".
- `data/docket/LATEST.md`: every case's fight on one page (also in the Monday email).
- `data/docket/<case>.md`: the same brief on its own.

**When it runs:** right after the war room, every weekday at about 8:45 AM Michigan time.

## Where the information comes from (all free)

| Source | What it gives | Notes |
|---|---|---|
| CourtListener (Free Law Project's free copy of PACER court records) | Docket entries: objections, joinders, committee appointments, DIP orders, plans, voting reports; free PDFs of the key documents when someone has already bought them on PACER | Big Chapter 11 cases are usually well covered. If CourtListener ever starts asking for a login, make a free account at courtlistener.com, copy your API token, and save it as the repo secret `COURTLISTENER_TOKEN`. |
| Court RSS feeds | Same-day docket lines (saved daily by the Chapter 11 tracker) | Houston (S.D. Texas) has no feed |
| SEC 8-Ks and exhibits | DIP terms, RSA support levels, **cleansing materials** (the private offers between the company and creditor groups, made public) | Public companies only |
| Your newsletter library | Pari Passu / PETITION paragraphs about the case | Often the clearest one-line summary of the fight |
| Google News | Recent headlines about creditors, lenders, objections | |

## How to read it

- **The fight in one look**: who backs the company, who is pushing back, the flashpoints, the money,
  the votes.
- **Who's who**: the side is a machine guess (a party that filed an objection or appears in
  "objection / dispute / lawsuit" sentences is "pushing back"; one that signed the RSA or funds the
  DIP is "with the company"). Always click through before you quote it.
- **Objections and lawsuits**: each row links to the filing. "Why these fights matter" explains
  each kind of fight in one line (DIP roll-ups, releases, credit bids, KEIPs, standing motions...).
- **Plan votes**: a class accepts when 2/3 of the dollars AND more than half of the holders that
  vote say yes. A rejecting class means the company needs a cramdown.
- **Interview questions**: built from the actual fight. Answer them out loud before you read the
  filings.

## Limits

- No AI reads the documents, so it pulls sentences and table rows by pattern. Quotes are verbatim;
  the labels are guesses.
- CourtListener only has a free PDF when someone already bought it on PACER. When the first-day
  declaration is not there, the case website link at the top of the case file has it for free.
- It covers the top 12 live cases (change `docket_cases` in `warroom.yaml`).

Run it yourself: `python docket.py` (or `python docket.py --only getty`). Tests:
`python examples/test_docket.py`.
