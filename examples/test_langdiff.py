"""
Offline check for altdata/langdiff.py: builds a fake "old" and "new" MD&A where management
quietly turns cautious, and prints the report. No internet needed.
Run from the repo folder:  python examples/test_langdiff.py
"""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from altdata import langdiff as L
old = """<html><body><div><span>ITEM 2.</span> <span>MANAGEMENT’S DISCUSSION AND ANALYSIS</span></div><p>see page 4</p>
<div>Item 3. Quantitative and Qualitative Disclosures</div>
<div>ITEM 2. MANAGEMENT’S DISCUSSION AND ANALYSIS OF FINANCIAL CONDITION</div>
<p>Revenue grew 25% to $500 million in the second quarter, driven by record demand for Omnipod 5 across all channels. We saw strong momentum in the pharmacy channel and record demand continued throughout the quarter. Record demand in the U.S. was broad-based.</p>
<p>We expect continued strong growth and are raising our full-year guidance.</p>
<p>Our gross margin was 69% reflecting favorable product mix and manufacturing efficiencies at our Malaysia plant.</p>
<table><tr><td>Revenue</td><td>500</td><td>400</td></tr></table>
<p>We had no borrowings under our credit agreement during the period and we remain in compliance.</p>
<div>Item 3. Quantitative and Qualitative Disclosures About Market Risk</div><p>stuff stuff</p></body></html>"""
new = old.replace("Revenue grew 25% to $500 million in the second quarter","Revenue grew 18% to $560 million in the third quarter")\
  .replace("record demand for Omnipod 5 across all channels","demand for Omnipod 5, partially offset by moderating new patient starts")\
  .replace("We saw strong momentum in the pharmacy channel and record demand continued throughout the quarter. Record demand in the U.S. was broad-based.","Pharmacy channel inventory destocking was a headwind and we may experience further pressure on pricing from competition.")\
  .replace("are raising our full-year guidance","now expects growth at the low end; we are lowering our full-year guidance")\
  .replace("we remain in compliance.","we remain in compliance. We entered into an amendment to our credit agreement to obtain a waiver of the leverage covenant.")
o, n = L.html_to_text(old), L.html_to_text(new)
assert L.cut_section(n, 'mdna').startswith('ITEM 2. MANAGEMENT'), 'skipped the table of contents?'
r = L.compare(L.cut_section(o,'mdna'), L.cut_section(n,'mdna'))
print(L.to_markdown("TEST MD&A","old","new",r))
assert r['guidance_old'] == ['raised'] and r['guidance_new'] == ['lowered']
assert any(k == 'covenant' for k, a, b in r['flags'])
print('All checks passed.')
