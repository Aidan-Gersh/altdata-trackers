"""Offline test for altdata/conftone.py + conf_watch.py helpers (no internet): python examples/test_conferences.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from altdata import conftone  # noqa: E402
import conf_watch  # noqa: E402

PR = """Acme Corp Provides Business Update at the Goldman Sachs 33rd Annual Global Retailing Conference
NEW YORK, Sept. 9, 2026 -- Acme Corp (NYSE: ACME) today provided an update ahead of its fireside chat at the Goldman Sachs 33rd Annual Global Retailing Conference.
Quarter-to-date comparable store sales are up low single digits, softer than the first quarter as traffic slowed in August.
The company now expects second quarter EPS at the low end of its guidance range of $1.10 to $1.20.
The company reaffirms its full year revenue outlook.
Forward-looking statements: this release contains forward-looking statements that involve risks and uncertainties and actual results may differ.
"""

RELEASE = """Acme Corp Reports First Quarter Results
Revenue grew 12% to $500 million with record traffic and strong momentum across every region. We are confident and
see robust demand, healthy margins and accelerating growth. Outlook: we expect full year revenue of $2.0 billion to $2.1 billion.
"""

TRANSCRIPT = "\n".join([
    "Goldman Sachs Global Healthcare Conference fireside chat",
    "Jane Analyst - Goldman Sachs: Thanks for being here. How are trends so far this quarter?",
    "John Smith - CEO: Thanks Jane. October trends were softer than we expected and demand moderated in the US.",
    "Jane Analyst - Goldman Sachs: Are you still comfortable with guidance for the year?",
    "John Smith - CEO: We remain on track, but we're cautious about the fourth quarter given destocking headwinds.",
    "Jane Analyst - Goldman Sachs: What about margins? Where do you see them going?",
    "Mary Lee - CFO: Margins are under some pressure from freight and we see a slower recovery than we planned.",
    "Jane Analyst - Goldman Sachs: And pricing? Any change there?",
    "Mary Lee - CFO: Pricing is stable. We think pricing holds in this environment for the rest of the quarter.",
    "Jane Analyst - Goldman Sachs: Last question, capital allocation?",
    "John Smith - CEO: Buybacks remain a priority and our balance sheet is in good shape for the long run.",
])

CALL = ("We delivered record revenue and strong momentum. Our Omnipod franchise expansion continues. "
        "Our Omnipod franchise expansion is accelerating. Omnipod franchise expansion drives growth. "
        "We expect revenue growth of 20% in 2027 and we target operating margin of 25% by 2028. ") * 3


def main():
    assert conftone.is_conference(PR)
    assert "Goldman Sachs 33rd Annual Global Retailing Conference" in conftone.conference_name(PR), conftone.conference_name(PR)
    assert conftone.doc_kind(PR) == "press release"
    r = conftone.analyze(PR, None, RELEASE, None, "release")
    labs = {lab for lab, _ in r["stance"]}
    assert {"lowered", "quarter-to-date", "reaffirmed"} <= labs, r["stance"]
    assert r["verdict"] == "below plan / low end", r["verdict"]
    assert r.get("tone_gap") is None  # too short to compare tone fairly
    assert "Forward-looking" not in " ".join(s for _, s in r["stance"])
    lab, q = conftone.best_quote(r["stance"])
    assert lab == "lowered" and "low end" in q

    turns = conftone.split_turns(TRANSCRIPT)
    assert len(turns) == 10, turns
    assert conftone.doc_kind(TRANSCRIPT, turns) == "transcript"
    host, mgmt, hosts = conftone.host_and_mgmt(turns)
    assert hosts == {"Jane Analyst"}, hosts
    assert "October trends" in mgmt and "How are trends" not in mgmt
    r2 = conftone.analyze(TRANSCRIPT, None, CALL, None, "call")
    assert r2["kind"] == "transcript"
    assert r2["verdict"] == "below plan / low end", r2["verdict"]   # "softer than we expected"
    assert any(g.startswith("omnipod franchise") for g, _ in r2["dropped"]), r2["dropped"]
    assert r2["unrepeated"], r2

    # nothing to say -> no update; not a conference -> rejected
    assert conftone.verdict([]) == "no update"
    assert not conftone.is_conference("Acme announces quarterly dividend of $0.25 per share payable in January.")
    assert conf_watch.ticker_of("Dollar Tree, Inc.  (DLTR)  (CIK 0000935703)") == "DLTR"
    assert conf_watch.ticker_of("T-Mobile US, Inc.  (TMUS, TMUSI, TMUSL)  (CIK 0001283699)") == "TMUS"
    assert conf_watch.ticker_of("Some Private Co  (CIK 0000000001)") == ""
    print("conferences self-test passed")


if __name__ == "__main__":
    main()
