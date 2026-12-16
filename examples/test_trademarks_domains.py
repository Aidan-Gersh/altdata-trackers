"""
Offline self-test for the trademark + domain tracker (no internet needed).
Feeds it a fake USPTO daily file, fake certificate logs and a fake new-domain list, runs it
twice, and checks that week 1 reports the right things and week 2 doesn't repeat them.
Run:  python examples/test_trademarks_domains.py
"""
import datetime as dt
import io
import os
import sys
import tempfile
import zipfile
from pathlib import Path

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from altdata import brandwatch as B  # noqa: E402
import trademarks_domains as W  # noqa: E402

TODAY = dt.date.today()
D = lambda n: (TODAY - dt.timedelta(days=n)).strftime("%Y%m%d")  # noqa: E731


def case(serial, mark, owner, filed, classes, itu=True, status="630", status_date=None, reg=""):
    cls = "".join(f"<classification><international-code>{c:03d}</international-code></classification>" for c in classes)
    return f"""<case-file><serial-number>{serial}</serial-number>
<case-file-header><filing-date>{filed}</filing-date><registration-date>{reg}</registration-date>
<status-code>{status}</status-code><status-date>{status_date or filed}</status-date>
<mark-identification>{mark}</mark-identification>
<intent-to-use-current-in>{'T' if itu else 'F'}</intent-to-use-current-in>
<use-application-currently-in>{'F' if itu else 'T'}</use-application-currently-in></case-file-header>
<case-file-statements><case-file-statement><type-code>GS0101</type-code><text>Wearable insulin pumps</text></case-file-statement></case-file-statements>
<classifications>{cls}</classifications>
<case-file-owners><case-file-owner><party-name>{owner}</party-name></case-file-owner></case-file-owners></case-file>"""


XML = ("<?xml version='1.0'?><trademark-applications-daily><application-information><file-segments><action-keys>"
       + case("99000001", "OMNIPOD 7", "Insulet Corporation", D(5), [10, 9])
       + case("99000002", "COCO CAFE", "All Market Inc.", D(3), [32], itu=False)
       + case("99000003", "TSLIM X3", "Tandem Diabetes Care, Inc.", D(4), [10])
       + case("99000004", "OMNIPODPRO", "Random Squatter LLC", D(2), [9])
       + case("88000005", "OLDNAME", "Insulet Corporation", "20200101", [10], status="602", status_date=D(6))
       + case("77000006", "BORING MARK", "Someone Else Inc", D(1), [25])
       + "</action-keys></file-segments></application-information></trademark-applications-daily>")


def fake_zip():
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w") as z:
        z.writestr("apc.xml", XML)
    return b.getvalue()


def fake_ct(domain):
    old = (TODAY - dt.timedelta(days=900)).isoformat()
    new = (TODAY - dt.timedelta(days=4)).isoformat()
    if domain == "insulet.com":
        return {"insulet.com": old, "www.insulet.com": old, "omnipod7-beta.insulet.com": new, "shop.insulet.com": new}, "crt.sh"
    return {domain: old}, "crt.sh"


RDAP = {"insulet.com": {"registrar": "MarkMonitor Inc.", "nameservers": ["ns1.insulet.com"], "registered": "1999-01-01"},
        "omnipod7.com": {"registrar": "MarkMonitor Inc.", "nameservers": ["ns1.insulet.com"], "registered": D(3)},
        "cheap-vitacoco.shop": {"registrar": "NameCheap, Inc.", "nameservers": ["dns1.registrar-servers.com"], "registered": D(2)}}


def main():
    tmp = Path(tempfile.mkdtemp())
    W.OUT = tmp
    W.TM_CSV, W.SUB_CSV, W.DOM_CSV = tmp / "trademarks.csv", tmp / "subdomains.csv", tmp / "new_domains.csv"
    os.environ["USPTO_API_KEY"] = "test"
    B.trademark_daily_files = lambda days=8, debug=False: [("apc.zip", "https://x/apc.zip")]
    B.download_daily_file = lambda url: fake_zip()
    B.ct_hosts = fake_ct
    B.new_domains = lambda days=7: ({"omnipod7.com", "cheap-vitacoco.shop", "unrelated.com", "insulet.com"}, "test list")
    B.rdap = lambda d: RDAP.get(d, {})
    import time
    time.sleep = lambda s: None

    W.main()
    md = (tmp / "LATEST.md").read_text()
    checks = {
        "own new filing found": "OMNIPOD 7" in md and "Your companies' new trademark filings: 2" in md,
        "intent-to-use explained": "Not on sale yet" in md and "Intent-to-use filings (product not on sale yet): 1" in md,
        "abandoned found": "Abandoned trademarks (name dropped): 1" in md and "OLDNAME" in md,
        "rival filing found": "TSLIM X3" in md and "Rivals' new trademark filings: 1" in md,
        "brand squatter found": "OMNIPODPRO" in md and "Others filing your brand words: 1" in md,
        "unrelated ignored": "BORING MARK" not in md,
        "new subdomains": "omnipod7-beta.insulet.com" in md and "shop.insulet.com" in md and "| PODD | www.insulet.com" not in md,
        "subdomain hint": "online store" in md and "test/dev environment" in md,
        "company domain spotted": "omnipod7.com" in md and "likely the company" in md,
        "squatter domain spotted": "cheap-vitacoco.shop" in md and "probably a third party" in md,
        "own domain not listed as new": "| PODD | insulet.com |" not in md,
        "date on line 1": md.splitlines()[0].endswith(TODAY.isoformat()),
    }
    W.CORE_CLASSES.clear()
    W.main()
    md2 = (tmp / "LATEST.md").read_text()
    checks["week 2 no repeats"] = ("Your companies' new trademark filings: 0" in md2 and "New subdomains in certificate logs: 0" in md2
                                   and "New domains containing your brand words: 0" in md2)
    os.environ.pop("USPTO_API_KEY")
    W.main()
    checks["no key -> clear note"] = "USPTO_API_KEY" in (tmp / "LATEST.md").read_text()
    bad = [k for k, v in checks.items() if not v]
    for k, v in checks.items():
        print(("PASS " if v else "FAIL ") + k)
    if bad:
        print(md)
        sys.exit(1)
    print("All trademark + domain checks passed.")


if __name__ == "__main__":
    main()
