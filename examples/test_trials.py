"""
Offline check for the clinical trial registry tracker (trials_watch.py): reading a record, spotting
an endpoint swap / delay / enrollment change / stopped trial between two versions, matching sponsors
to tickers, and building the report with its "why it matters" box. No internet needed.
Run from the repo folder:  python examples/test_trials.py
"""
import copy
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import trials_watch as T

FAILS = []


def check(name, cond):
    print(("PASS " if cond else "FAIL ") + name)
    if not cond:
        FAILS.append(name)


def study(status="RECRUITING", pcd="2027-03", enroll=300, etype="ESTIMATED", primary=None, arms=None,
          why="", sponsor="Acme Bio, Inc.", phases=("PHASE3",)):
    return {"protocolSection": {
        "identificationModule": {"nctId": "NCT01234567", "briefTitle": "A Study of AB-101 in Gout", "acronym": "ACME-3"},
        "statusModule": {"overallStatus": status, "whyStopped": why, "primaryCompletionDateStruct": {"date": pcd},
                         "lastUpdatePostDateStruct": {"date": "2026-12-10"}},
        "designModule": {"phases": list(phases), "enrollmentInfo": {"count": enroll, "type": etype}},
        "sponsorCollaboratorsModule": {"leadSponsor": {"name": sponsor, "class": "INDUSTRY"}},
        "outcomesModule": {"primaryOutcomes": primary or [{"measure": "Percent of patients with serum urate < 6 mg/dL",
                                                           "timeFrame": "Month 6"}]},
        "armsInterventionsModule": {"armGroups": [{"label": a} for a in (arms or ["AB-101 low dose", "AB-101 high dose", "Placebo"])]},
        "conditionsModule": {"conditions": ["Gout"]}}}


cfg = T.yaml.safe_load(open(os.path.join(T.ROOT, "trials.yaml")))
old = T.fields(study())
check("html entities cleaned", T.clean("a &#x2F; b") == "a / b")
check("fields read", old["nct_id"] == "NCT01234567" and old["enroll"] == 300 and old["phases"] == ["PHASE3"])

new = T.fields(study(pcd="2027-12", enroll=420,
                     primary=[{"measure": "Change from baseline in tophus area", "timeFrame": "Month 12"}],
                     arms=["AB-101 low dose", "Placebo"]))
flags = T.diff(old, new, cfg)
signs = [f[1] for f in flags]
check("endpoint swap found", "Primary endpoint changed" in signs)
check("9-month delay found", "Delay 6+ months" in signs)
check("enrollment raise found", "Enrollment target raised" in signs)
check("dropped arm found", "Arm dropped" in signs)

wording = T.fields(study(primary=[{"measure": "Percentage of patients with serum urate < 6 mg/dL", "timeFrame": "Month 6"}]))
check("small wording edit is ignored", T.diff(old, wording, cfg) == [])

timing = T.fields(study(primary=[{"measure": "Percent of patients with serum urate < 6 mg/dL", "timeFrame": "Month 12"}]))
check("time frame change", [f[1] for f in T.diff(old, timing, cfg)] == ["Endpoint timing changed"])

stop = T.fields(study(status="TERMINATED", why="Futility at the planned interim analysis"))
fl = T.diff(old, stop, cfg)
check("termination + futility reason", fl and fl[0][1] == "Terminated" and "efficacy/futility" in fl[0][3])
check("stop reasons", T.stop_reason("Company decided to stop funding the program") == "funding"
      and T.stop_reason("slow enrollment") == "slow enrollment" and T.stop_reason("") == "no reason given"
      and T.stop_reason("Business decision; no safety concerns.") == "business/strategy")

short = T.fields(study(status="ACTIVE_NOT_RECRUITING", enroll=150, etype="ACTUAL"))
check("closed short of target", "Recruitment closed short of target" in [f[1] for f in T.diff(old, short, cfg)])
check("no change = no flags", T.diff(old, copy.deepcopy(old), cfg) == [])

# sponsor matching (fake SEC list)
T.TICKERS.update({"ACME": (1, "Acme Bio Inc"), "PODD": (2, "INSULET CORP"), "RHHBY": (3, "Roche Holding")})
T.NAME_TO_TICKER.update({T.norm("Acme Bio Inc"): "ACME", T.norm("INSULET CORP"): "PODD"})
check("name match", T.match_sponsor("Acme Bio, Inc.", cfg)[0] == "ACME")
check("focus match", T.match_sponsor("Insulet Corporation", cfg)[:2] == ("PODD", "yours"))
check("alias match", T.match_sponsor("Hoffmann-La Roche", cfg)[0] == "RHHBY")
check("no false match", T.match_sponsor("University of Michigan", cfg)[0] == "")

# report
r1 = T.make_row(new, "ACME", "", None, False, flags, "7", "2026-12-10")
r1.update(move=-2.0, xbi=1.0, quiet="yes", pipeline_n=3)
r1["signs"] += "; Pipeline-concentrated; Quiet (no SEC filing names it)"
r2 = T.make_row(stop, "PODD", "yours", cfg["focus"][0], False, fl, "9", "2026-12-11")
status = {"since": "2026-12-08", "updated": 2500, "matched": 900, "companies": 210, "checked": 650, "errors": [], "skipped": 0}
md = T.report([r1, r2], [r1, r2], status, cfg)
check("report title has date on line 1", md.splitlines()[0].startswith("# Clinical trial registry changes: 20"))
check("report sections", all(s in md for s in ["## Your names and peers", "## Biggest changes this week",
                                                "## Primary endpoint changes", "## Trials stopped"]))
box = T.add_why(md)
check("why box added", "why:start" in box and "Primary endpoint changed mid-trial" in box and "Quiet change at a small company" in box)

print("\n" + ("ALL PASS" if not FAILS else f"{len(FAILS)} FAILED: {FAILS}"))
sys.exit(1 if FAILS else 0)
