"""
Offline check for the competition radar: date reading, scoring (keeps finance comps, drops
startup pitch nights), Linktree/feed/search-result parsing, dedupe against known comps, and the
report. No internet needed.  Run from the repo folder:  python examples/test_comp_radar.py
"""
import datetime as dt
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import yaml
import comp_radar as R

R.TODAY = dt.date(2026, 12, 14)
D = dt.date
cfg = yaml.safe_load(open(os.path.join(R.ROOT, "comp_radar.yaml")))

# ---- dates
ds = R.find_dates("Registration closes at 23:59 on 10 January 2027, and the competition starts Jan 11.")
assert ds[0]["date"] == D(2027, 1, 10) and ds[0]["deadline"] and ds[0]["has_year"], ds
assert ds[1]["date"] == D(2027, 1, 11) and not ds[1]["has_year"], ds
assert R.find_dates("Submit by March 5th, 2027")[0]["date"] == D(2027, 3, 5)
assert R.find_dates("deadline 2027-02-01")[0]["deadline"]
assert R.find_dates("teams may 5 times enter") == []                  # verb "may" isn't a date
assert R.find_dates("held in May 2027") == []                          # no day -> no date
assert R.next_deadline("Finals on April 2, 2027. Applications due February 20, 2027.")["date"] == D(2027, 2, 20)
assert R.next_deadline("Applications were due January 11, 2026.") is None    # past

# ---- scoring
s = R.score_text("UK & Europe Restructuring Competition 2027 - register now, Warwick Finance Society", cfg)
assert s and s[1] == "restructuring" and s[0] >= 8, s
s = R.score_text("Intercollegiate Stock Pitch Competition 2027: applications open to all universities", cfg)
assert s and s[1] == "stock pitch" and s[0] >= 8, s
assert R.score_text("Startup pitch competition for student entrepreneurs 2027", cfg) is None
assert R.score_text("High school stock pitch competition", cfg) is None
assert R.score_text("Finance society annual dinner 2027", cfg) is None             # not a competition
assert R.score_text("Basketball competition finals", cfg) is None
mba = R.score_text("Credit pitch competition, MBA teams only", cfg)
assert mba and mba[0] < 6, mba
recap = R.score_text("Team wins the 2026 stock pitch competition", cfg)
assert recap and recap[3], recap

# corporate news that happens to say "competition" and "restructuring" is not a student comp
assert R.score_text("LIV Golf: Competition secures $300m investment to emerge from restructuring", cfg) is None
assert R.score_text("Company Restructuring: Processes, Examples, and Key Concepts competition", cfg) is None
# a finance society's link only needs a competition word
soc = R.score_text("CamSIF Pitch Day Sign-Up Form", cfg, society=True)
assert soc and soc[0] >= 4, soc
assert R.score_text("Editor Application", cfg, society=True) is None
# deadline words from the previous line don't leak onto the next date
ds = R.find_dates("Registration deadline: December 11, 2026. Teams notified: January 15, 2027.")
assert ds[0]["deadline"] and not ds[1]["deadline"], ds

# ---- region
assert R.guess_region("https://www.warwick.ac.uk/x", "") == "UK"
assert R.guess_region("https://example.com", "held in Toronto") == "Canada"

# ---- url keys
assert R.canon("https://www.Example.com/a/?utm_source=x&id=3") == "example.com/a?id=3"
assert R.canon("https://example.com/a/") == R.canon("http://example.com/a")

# ---- linktree parsing (embedded JSON like linktr.ee pages)
nd = {"props": {"pageProps": {"links": [
    {"title": "UK & Europe Restructuring Competition 2027", "url": "https://forms.gle/8MG3AYa9MBgrupXNA"},
    {"title": "Join our mailing list", "url": "https://example.com/join"},
    {"title": "Profile", "url": "https://linktr.ee/other"}]}}}
html = f'<html><script id="__NEXT_DATA__" type="application/json">{json.dumps(nd)}</script></html>'
links = R.parse_linktree(html)
assert ("UK & Europe Restructuring Competition 2027", "https://forms.gle/8MG3AYa9MBgrupXNA") in links, links
assert all("linktr.ee" not in u for _, u in links)
assert R.LINK_COMP_RE.search(links[0][0])
assert not R.LINK_COMP_RE.search("Join our mailing list https://example.com/join")

# ---- feed parsing
rss = b"""<?xml version="1.0"?><rss><channel><item><title>Announcing our Restructuring Case Competition</title>
<link>https://restructuringnewsletter.com/p/case-comp</link><description>Sign-ups open, due October 8, 2027</description>
<pubDate>Mon, 01 Dec 2026 10:00:00 GMT</pubDate></item></channel></rss>"""
items = R.parse_feed(rss)
assert items[0]["url"].endswith("/case-comp") and "Sign-ups" in items[0]["snippet"]

# ---- DuckDuckGo redirect links
assert R._ddg_url("//duckduckgo.com/l/?uddg=https%3A%2F%2Fexample.com%2Fcomp&rut=x") == "https://example.com/comp"

# ---- candidates: noise and known comps removed, duplicates merged
raw = [
    {"title": "Princeton Stock Pitch", "url": "https://princetonstockpitch.vercel.app/", "snippet": "stock pitch competition 2027", "source": "Bing"},
    {"title": "Oxford Restructuring Challenge 2027", "url": "https://oxsoc.example.ac.uk/rx?utm_source=a", "snippet": "students register by Feb 1", "source": "Bing"},
    {"title": "Oxford Restructuring Challenge 2027", "url": "https://oxsoc.example.ac.uk/rx/", "snippet": "students register", "source": "DuckDuckGo"},
    {"title": "Startup Pitch Night 2027", "url": "https://x.com/s", "snippet": "entrepreneur pitch competition", "source": "Bing"},
    {"title": "LSE Investment Society Stock Pitch Competition 2027", "url": "https://lsesu.example.com/pitch", "snippet": "intercollegiate, apply now", "source": "Mojeek"},
]
cands = R.build_candidates(raw, cfg, R.known_list(cfg), [], log=lambda *a: None)
titles = [c["title"] for c in cands]
assert "Princeton Stock Pitch" not in titles, titles                     # already known
assert not any("Startup" in t for t in titles), titles                    # noise
assert sum("Oxford" in t for t in titles) == 1, titles                    # merged
ox = next(c for c in cands if "Oxford" in c["title"])
assert ox["kind"] == "restructuring" and ox["region"] == "UK" and "DuckDuckGo" in ox["sources"], ox

# ---- report + calendar
R.HEALTH.ok("Bing")
md = R.render(cfg, [{"date": D(2027, 1, 10), "name": "Warwick RX", "what": "registration", "url": "https://linktr.ee/wfsocieties",
                     "source": "comp_radar.yaml (confirmed)"}], cands, [], [], [], True,
              {"queries": 1, "linktrees": 1, "feeds": 1, "known": 1})
assert md.startswith("# Competition radar: 2026-12-14")
assert "## Deadlines coming up" in md and "## New this week" in md and "Oxford" in md
assert md.index("## Deadlines") < md.index("## New this week")            # digest shows the first 2 sections
cal = R.ics([{"date": D(2027, 1, 10), "name": "Warwick RX", "what": "registration", "url": "u"}])
assert "DTSTART;VALUE=DATE:20270110" in cal

print("comp radar offline test: all checks passed")
print(md)
