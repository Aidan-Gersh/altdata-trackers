"""Offline test for altdata/calls.py (no internet needed): python examples/test_calls.py"""
import os, sys, random
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import pandas as pd
from altdata import calls

FILL = ("Our teams executed well across the business and we continued to invest in innovation, "
        "commercial capability and manufacturing scale to support customers and patients worldwide. ")


def fake_call(q, evasive=False, drop_point=False):
    rnd = random.Random(q)
    paras = [("Operator", "Good morning and welcome to the Acme third quarter earnings call."),
             ("Jane Roe", "Thank you. Joining me today are John Smith, our Chief Executive Officer, and Mary Lee, our Chief Financial Officer."),
             ("John Smith", "We delivered a strong quarter with record revenue. " + (FILL * 12) +
              ("" if drop_point else "Our gross margin expansion story remains intact and we remain on track for 30% operating margin by 2027. ") +
              ("This was a fantastic, tremendous, phenomenal quarter. " if evasive else "")),
             ("Mary Lee", "Revenue grew 12% to $500 million. " + FILL * 12 +
              "We expect free cash flow of $200 million in fiscal 2027 and we target net leverage of 2 times. "),
             ("Operator", "We will now begin the question-and-answer session. Your first question comes from the line of Bob Analyst with Big Bank. Please go ahead.")]
    for i in range(6):
        an = ["Bob Analyst", "Sue Writer", "Tom Quant"][i % 3]
        paras.append(("Operator", f"Your next question comes from the line of {an} with Some Securities. Your line is open."))
        paras.append((an, "Thanks for taking the question. Can you talk about pricing in the pump market, competitive dynamics with Tandem, "
                          "and whether the new customer starts slowdown in the United States is temporary? " * 2))
        if evasive:
            ans = ("Look, as you know, we don't break that out, and obviously it's too early to say. Maybe we'll follow up offline. "
                   "We think it could possibly be fine, sort of, we believe. " * 6)
        else:
            ans = ("Sure. Pricing in the pump market was stable, competitive dynamics with Tandem were unchanged, and new customer starts "
                   "in the United States grew 8% because of type 2 adoption. " * 6)
        paras.append(("John Smith", ans))
        if evasive and i == 1:
            paras.append((an, "Sorry to press on this, just to clarify, is the 30% margin target still valid? I didn't hear you repeat it."))
            paras.append(("Mary Lee", "We're not going to update targets today."))
    paras += [("Operator", "This concludes the call.")] * 10
    return paras

calls.MIN_PARAS = 10
calls.MIN_WORDS = 1000
texts, rows = {}, []
for q in range(1, 9):
    k = ("ACME", 2024 + (q - 1) // 4, (q - 1) % 4 + 1)
    texts[k] = fake_call(q, evasive=(q == 8), drop_point=(q == 8))
    rows.append({"symbol": "ACME", "fiscal_year": k[1], "fiscal_quarter": k[2], "report_date": f"2025-{q:02d}-15", "n_paras": len(texts[k])})
idx = pd.DataFrame(rows)

m, p = calls.score_call(texts[("ACME", 2024, 1)])
assert m, p
print("roles:", p["roles"], "| analysts:", sorted(p["analysts"]), "| mgmt:", sorted(p["mgmt"]))
assert p["roles"].get("John Smith") == "CEO" and p["roles"].get("Mary Lee") == "CFO", p["roles"]
assert p["analysts"] == {"Bob Analyst", "Sue Writer", "Tom Quant"}
hist = calls.history_frame("ACME", idx, texts)
print(hist[["report_date", "shift_score", "nonanswer_rate", "reask_rate", "drivers"]].to_string())
assert hist.shift_score.iloc[-1] > 70, hist.shift_score.iloc[-1]
assert hist.shift_score.iloc[-2] < 60
md, info = calls.deep_dive("ACME", idx, texts, hist)
print(md)
assert "Most evasive" in md and info["top_exchanges"]
assert any("margin" in g or "track" in g for g, _ in info["talking_points"]["dropped"]), info["talking_points"]
print("ALL TESTS PASSED")
