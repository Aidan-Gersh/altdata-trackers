# Competition radar

Every Monday at about **7:45 AM Michigan time**, GitHub scans the web for new undergrad
**stock pitch, investment, credit and restructuring competitions** in the US, UK, Europe and
Canada. The Monday digest email then shows you two things only:

1. **Deadlines coming up** in the next 75 days, and
2. **New this week**: competitions the radar has never shown you before.

It's free: it runs on GitHub's computers and uses no Claude credits.

## Where it looks

| Source | Why it matters |
|---|---|
| Free search engines (Bing, DuckDuckGo, Mojeek), ~25 searches | Broad net, including searches aimed at Linktrees, Instagram posts, Google Forms, Eventbrite and UK university (.ac.uk) sites |
| Google News (US, UK and Canada editions) | Announcements, plus "Team X won the 2026 Y competition" stories, which are often the only public trace of a comp |
| Student finance societies' **Linktrees** | Every link they ever posted is remembered, so a **new** link that looks like a competition or a sign-up form gets flagged. This is how the Warwick restructuring comp was found, which plain web search missed. New society Linktrees found in searches get added to the watch list on their own. |
| Newsletter feeds (Pari Passu) | Pari Passu runs and sponsors restructuring comps |
| Pages of competitions you already know | Flags when a page shows new dates or starts mentioning next year (a new edition) |

**Instagram:** Instagram can't be read without logging in, so the radar finds Instagram posts
through search engines and lists the society accounts that posted about competitions, for
you to follow.

**Scores:** each find gets a score. Restructuring, distressed, credit and stock pitch words
count most; mentioning next year, "register", "intercollegiate" or "open to all universities"
adds points; startup pitch nights, high-school contests and "MBA only" are dropped or marked
down. Only finds at `min_score` (4) or above are shown.

## Everyday use (all in `comp_radar.yaml`, edit on github.com with the pencil icon)

- **Already know a comp, or decided to enter one?** Add it under `known:`. It stops showing as
  new, and the radar watches its page for new dates.
- **Know a deadline for sure?** Add `deadline: 2027-03-05` to that entry. It shows in
  "Deadlines coming up" and in the calendar file.
- **Not for you?** Add it under `known:` with `ignore: true`.
- **Found a society Linktree?** Add the part after `linktr.ee/` under `linktrees:`.
- **Too noisy / too quiet?** Raise or lower `min_score`.
- **Calendar:** download `data/comp_radar/deadlines.ics` and import it into Google or Apple
  Calendar.
- **Run it now:** Actions tab > **Weekly competition radar** > **Run workflow**.

## For Claude

`comp_radar.py` is stdlib + requests/bs4/yaml. History is in `data/comp_radar/`: `seen.csv`
(every scored find, `first_seen`/`last_seen`, deadline if one was found on its page),
`linktree_links.csv`, `linktrees_discovered.csv`, `instagram_accounts.csv`, `pages/` (last
text of each known page), `run_log.csv` (source health). A find is "new" when its URL key and
its title (fuzzy match) are not in `seen.csv` or `known:`. Dates found automatically are only
trusted when they carry an explicit year and sit near deadline words. Offline test:
`python examples/test_comp_radar.py`. When hunting comps for the owner, read `seen.csv` first.
