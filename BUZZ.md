# Social product buzz (buzz_watch.py)

**What it answers:** is a consumer brand winning or losing the conversation against its rivals,
and are people happy or angry about it, weeks before a 10-Q could tell you?

Report: `data/buzz/LATEST.md` (also on Pitch HQ and in the Monday email). Runs every Monday, free.

## How it works, in plain English

1. **Same places for every brand.** Each group in `buzz.yaml` (e.g. "Running shoes") lists the
   subreddits where those customers talk (r/running, r/RunningShoeGeeks...) and the brands that
   compete there (On, Hoka, Nike, Brooks, ASICS...). Every brand is counted in the SAME subreddits.
2. **Mentions.** It reads every post from last week (Monday to Sunday) in those subreddits from
   Arctic Shift, a free archive of all of Reddit (no key, no login), and counts the posts that name
   each brand (whole words only, so "hoka" never matches "hokaido"). Groups with `comments: true`
   also count comments, using the archive's "count per week" feature.
3. **Share of voice** = a brand's mentions / all brands' mentions in the group. If a subreddit just
   gets busier, every brand rises together and the shares don't move, so share is the fair number.
4. **Tone.** In the sentences that name the brand: love / bought / "switched to" words vs cancel /
   returned / "switched from" / overpriced words. Net tone = (positive - negative) / mentions,
   from -100 to +100. Reddit leans negative for everyone, so compare a brand with its own history
   and its rivals, never with zero.
5. **History from day one.** The first run rebuilds ~16 weeks of mention counts from the archive,
   so share-of-voice moves show immediately. (Tone history starts with the first run, because tone
   needs the post text.) The tracker cross-checks the archive's counts against the posts it read
   itself and refuses to save history if they disagree.
6. **Movers** are flagged only for brands with at least 8 mentions a week: share gains/losses of 3+
   points vs the 4-week average, mention spikes (2x+), and sour or souring tone. The "Why it
   matters" box at the top explains each flag and what it means for your theses.

## What about TikTok?

There is no free, allowed way to read TikTok counts from a script. TikTok's Research API is only
for approved academic projects; TikTok's Creative Center shows just the top 3 trending hashtags to
logged-out visitors, and reading its hidden endpoints would break its rules. So the tracker
sticks to Reddit. If you ever get TikTok Research API access through a Michigan
faculty project, it can be added as another source.

### YouTube video buzz is off on purpose

Checked Dec 2026: [YouTube's API rules](https://developers.google.com/youtube/terms/developer-policies)
say an app like this can't keep view statistics for more than 30 days (III.E.4.b) or add up numbers
across different channels (III.E.2.a). This tracker saves a weekly history in a public repo, so it
would break both. No key is needed; the Reddit part is the tracker.

## Changing what it tracks

Edit `buzz.yaml` on github.com (pencil icon, then **Commit changes**). To add a group, copy a
block. Put each brand's most specific name FIRST in `aliases` (the archive's weekly counts use the
first alias). Avoid aliases that mean other things ("on running", never "on").

## Limits to keep in mind

- Reddit skews young, male and online; it is great for sneakers, apps, coffee and diabetes tech,
  weak for products people buy without talking about them.
- A spike usually FOLLOWS news (a recall, a price hike). It confirms; it doesn't predict. Read the
  "most-discussed posts" links to see the why.
- The archive can lag a few days. If a subreddit shows "no posts returned" in Run status, it
  usually catches up by the next week.
- **The source can disappear.** Arctic Shift stopped collecting on Dec 17, 2026 (its maintainer says
  [Reddit started blocking something](https://github.com/ArthurHeitmann/arctic_shift/issues/99)) and its
  API then went down with no return date. While it is down the report says so and saves nothing.
- The run stops itself before 3 hours. The public repo's minutes are free.
