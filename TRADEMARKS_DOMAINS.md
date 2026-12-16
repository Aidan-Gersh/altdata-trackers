# Trademark + domain filings tracker (plain-English guide)

**What it is.** Before a company announces a product, a new market or a campaign, it usually leaves
three public traces, often months early:

1. **A trademark filing** for the name. In the US a company can file on an "intent to use" basis,
   meaning *we plan to sell this but aren't yet*. It then has to prove use within about 3 years
   (usually 6-18 months). The filing lists the **class** of goods (e.g. class 10 = medical devices,
   32 = soft drinks, 40 = manufacturing for others) and a short description of the products.
2. **An HTTPS certificate** for a new web address (like `omnipod7-beta.insulet.com`). Every
   certificate on the internet must be logged in public "certificate transparency" logs, so new
   subdomains show up there the day the website is set up, even if it's still hidden.
3. **A new domain name** (like `omnipod7.com`). Lists of domains registered each day are free.

None of these are in a press release or the Street's model. This tracker reads all three every
Monday for the companies in `trademarks_domains.yaml` and writes
[`data/trademarks_domains/LATEST.md`](data/trademarks_domains/LATEST.md), with a "Why it matters"
box and a "What it may mean" column on every row.

**When it runs.** Mondays 13:05 UTC (8:05 AM Michigan), on GitHub's free computers. No Claude credits.
It's in the Monday digest email and on Pitch HQ (shelf "Your watchlist's alt data").

## How to read the report

| Section | What it shows | How to use it |
|---|---|---|
| Your companies' trademark activity | New filings, abandoned names (dropped products?) and new registrations in the last 3 weeks | Read the goods text. A product name in a class the company has never filed in = new category. Intent-to-use = not on sale yet. |
| Rivals' new trademark filings | Same, for the rivals listed under `peers:` | A rival's launch in your company's core class is competition the bull case may not price. |
| Others filing your brand words | Anyone else filing a mark containing your brand words | Usually squatters; a big partner's co-brand can reveal a deal. |
| New subdomains | Web addresses whose first-ever certificate is under 30 days old | The "What it may mean" column labels shop/test/beta/careers/country sites. Product names here are the classic launch tell. |
| New domains with your brand words | Brand-word domains registered in the last ~10 days, with registrar and who probably owns it | "Likely the company" (same name servers / registrar as the main site) = launch prep. Retail registrars = squatters. |

Each trademark row links to **TSDR**, the USPTO's page for that filing (full goods list, documents,
specimen photos once it's in use).

## Data sources (all free)

- **USPTO trademark daily application files** (Open Data Portal, product `TRTDXFAP`): every trademark
  case that changed that day. Needs the free `USPTO_API_KEY` secret.
- **crt.sh** (full certificate history; often slow) with **Cert Spotter** as the backup (only current
  certificates, so its first run is just a baseline). No key.
- **WhoisDS free newly-registered-domain list**, via the `cenk/nrd` mirror (last 10 days in one file),
  falling back to WhoisDS's own daily files. No key.
- **RDAP** (rdap.org): who a domain is registered through and its name servers. No key.

## Waiting on you: the USPTO key (one-time, ~10 minutes)

Until this is done, the trademark part says "not checked" and the domain parts still run. The same
key also turns on patents in the contracts + patents tracker.

1. Go to https://data.uspto.gov/apikey and sign in (create a USPTO.gov account and verify with ID.me if asked).
2. Copy the API key it shows you.
3. In this repo on GitHub: **Settings → Secrets and variables → Actions → New repository secret**.
   Name: `USPTO_API_KEY`. Secret: paste the key. Click **Add secret**.
4. Actions tab → **Trademark and domain filings** → **Run workflow** to test it now.

(Claude can't type API keys for you; that part is yours.)

## Changing who it watches

Edit `trademarks_domains.yaml`: `owners` (how USPTO writes the company name; part of the name is
enough), `domains`, `keywords` (brand words), `peers` (rivals' owner names). Find a company's owner
name by searching its brand at https://tmsearch.uspto.gov.

## Files

- `trademarks_domains.py`: the tracker. `altdata/brandwatch.py`: the downloaders and the rules that
  label each finding. `examples/test_trademarks_domains.py`: offline self-test (runs before every run).
- `data/trademarks_domains/trademarks.csv`, `subdomains.csv`, `new_domains.csv`: history, so nothing is
  reported twice. Delete a line to have it reported again.
- Debugging the USPTO part: set `TM_DEBUG=1` to print the raw USPTO reply.
