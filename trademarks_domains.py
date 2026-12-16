"""
trademarks_domains.py: weekly "what are they about to launch?" tracker.

What it does, in plain English (every Monday on GitHub's free computers, no Claude credits):
  1. Reads the last week of USPTO daily trademark files and keeps every case where the owner
     is one of your companies, a rival, or anyone using your brand words. New filings,
     abandoned names and fresh registrations are listed with what the goods class means.
     (Needs the free USPTO_API_KEY secret; skipped with a note until it is added.)
  2. Asks the certificate transparency logs (crt.sh, Cert Spotter) for every subdomain of each
     company's domains and lists the ones whose first HTTPS certificate is new.
  3. Scans the free list of domains registered worldwide in the last ~10 days for your brand
     words, then asks the registry (RDAP) who registered each one, to tell "the company
     preparing a launch" from "a squatter".
Output: data/trademarks_domains/LATEST.md (+ CSV history). Settings: trademarks_domains.yaml.
Guide: TRADEMARKS_DOMAINS.md.
"""
import csv
import datetime as dt
import os
import sys
import time
from pathlib import Path

import yaml

from altdata import brandwatch as B

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "data" / "trademarks_domains"
TM_CSV, SUB_CSV, DOM_CSV = OUT / "trademarks.csv", OUT / "subdomains.csv", OUT / "new_domains.csv"
TM_COLS = ["run_date", "ticker", "group", "event", "serial", "mark", "owner", "filed", "classes", "basis", "goods"]
SUB_COLS = ["ticker", "domain", "host", "first_cert", "first_seen_run", "source"]
DOM_COLS = ["run_date", "ticker", "domain", "keyword", "registrar", "registered", "owner_guess"]
DEBUG = os.environ.get("TM_DEBUG") == "1"


def read_csv(path):
    if not path.exists():
        return []
    with open(path, newline="", encoding="utf-8") as f:
        return list(csv.DictReader(f))


def append_csv(path, cols, rows):
    if not rows:
        return
    new = not path.exists()
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=cols, extrasaction="ignore")
        if new:
            w.writeheader()
        w.writerows(rows)


def cell(s, n=90):
    s = str(s or "").replace("|", "/").replace("\n", " ").strip()
    return s if len(s) <= n else s[: n - 1] + "…"


def tm_meaning(ev, case, group):
    classes = case["classes"]
    what = B.class_meaning(classes)
    if ev == "abandoned":
        return "Name dropped: a product or campaign may have been shelved (or just a lapsed filing)."
    if ev == "registered":
        return f"Now a registered mark ({what}); for intent-to-use filings this means the product is on sale."
    if "intent" in case["basis"]:
        base = f"Not on sale yet: a planned product in {what}. US intent-to-use filers must start selling within ~3 years, usually 6-18 months."
    elif "in use" in case["basis"]:
        base = f"Already selling under this name ({what}): a launch you can check for in stores and on the site."
    else:
        base = f"Foreign filer extending a mark to the US ({what}): US launch or licensing prep."
    if group == "peer":
        base = "Rival: " + base
    if group == "brand":
        base = "Someone else is filing your company's brand word: squatter, licensee or a rival's copycat. " + base
    new_cat = set(classes) - CORE_CLASSES.get(case.get("_ticker"), set())
    if group == "own" and new_cat and CORE_CLASSES.get(case.get("_ticker")):
        base += f" NEW category for them: class {', '.join(map(str, sorted(new_cat)))}."
    return base


CORE_CLASSES = {}   # ticker -> classes seen in its past filings (filled from history)


def run_trademarks(cfg, today, status):
    rows = []
    if not B.uspto_key():
        status.append("USPTO trademarks: skipped: needs the free USPTO_API_KEY secret (steps in TRADEMARKS_DOMAINS.md)")
        return rows, False
    since = (today - dt.timedelta(days=cfg.get("trademark_days", 21))).isoformat()
    own, peers, brands = [], [], []
    for c in cfg["companies"]:
        own += [(B.norm(o), c["ticker"]) for o in c.get("owners") or []]
        peers += [(B.norm(o), c["ticker"]) for o in c.get("peers") or []]
        brands += [(B.norm(k).replace(" ", ""), c["ticker"]) for k in c.get("keywords") or []]
    seen = {(r["serial"], r["event"]) for r in read_csv(TM_CSV)}
    for r in read_csv(TM_CSV):
        if r["group"] == "own" and r["classes"]:
            CORE_CLASSES.setdefault(r["ticker"], set()).update(int(x) for x in r["classes"].split(";") if x)
    try:
        files = B.trademark_daily_files(cfg.get("trademark_files_days", 8), debug=DEBUG)
    except Exception as e:  # noqa: BLE001
        status.append(f"USPTO trademarks: FAILED listing daily files: {str(e)[:160]}")
        return rows, False
    if not files:
        status.append("USPTO trademarks: no daily files in the window (holiday week?)")
        return rows, True
    n_cases = 0
    for name, url in files:
        try:
            blob = B.download_daily_file(url)
        except Exception as e:  # noqa: BLE001
            status.append(f"USPTO trademarks: could not download {name}: {str(e)[:120]}")
            continue
        for case in B.iter_zip_cases(blob):
            n_cases += 1
            ev = B.status_event(case, since)
            if not ev or (case["serial"], ev) in seen:
                continue
            owners = [B.norm(o) for o in case["owners"]]
            mark = B.norm(case["mark"]).replace(" ", "")
            hit = None
            for key, t in own:
                if any(key in o for o in owners):
                    hit = ("own", t)
                    break
            if not hit:
                for key, t in peers:
                    if any(key in o for o in owners):
                        hit = ("peer", t)
                        break
            if not hit and ev == "new filing":
                for key, t in brands:
                    if key and key in mark:
                        hit = ("brand", t)
                        break
            if not hit:
                continue
            seen.add((case["serial"], ev))
            case["_ticker"] = hit[1]
            rows.append({"run_date": today.isoformat(), "ticker": hit[1], "group": hit[0], "event": ev,
                         "serial": case["serial"], "mark": case["mark"], "owner": "; ".join(case["owners"])[:120],
                         "filed": case["filed"], "classes": ";".join(map(str, case["classes"])),
                         "basis": case["basis"], "goods": case["goods"], "_meaning": tm_meaning(ev, case, hit[0])})
        del blob
    status.append(f"USPTO trademarks: worked ({len(files)} daily files, {n_cases:,} cases read, {len(rows)} matches)")
    return rows, True


def run_subdomains(cfg, today, status):
    cutoff = (today - dt.timedelta(days=cfg.get("subdomain_days", 30))).isoformat()
    old = read_csv(SUB_CSV)
    seen = {r["host"] for r in old}
    tracked = {r["domain"] for r in old}
    new_rows, counts = [], {}
    for c in cfg["companies"]:
        for d in c.get("domains") or []:
            try:
                hosts, src = B.ct_hosts(d)
            except Exception as e:  # noqa: BLE001
                status.append(f"Certificates {d}: FAILED: {str(e)[:150]}")
                continue
            counts[d] = len(hosts)
            # Cert Spotter only knows CURRENT certificates, so on a domain's first run every name
            # would look new: treat that run as the baseline instead.
            baseline = "Cert Spotter" in src and d not in tracked
            for h, first in sorted(hosts.items()):
                if h in seen:
                    continue
                seen.add(h)
                new_rows.append({"ticker": c["ticker"], "domain": d, "host": h, "first_cert": first,
                                 "first_seen_run": today.isoformat(), "source": src, "_baseline": baseline})
            status.append(f"Certificates {d}: worked ({len(hosts)} names, {src})")
            time.sleep(2)
    append_csv(SUB_CSV, SUB_COLS, new_rows)
    fresh = [r for r in new_rows if r["first_cert"] >= cutoff and not r["_baseline"]]
    for r in fresh:
        r["_meaning"] = B.subdomain_hint(r["host"], r["domain"])
    # Context: everything first certified in the last N days (from history), minus "www." twins
    # and internal IT machines, so a quiet week still shows what was built recently.
    ctx_cut = (today - dt.timedelta(days=cfg.get("context_days", 120))).isoformat()
    fresh_hosts = {r["host"] for r in fresh}
    context = []
    for r in old + new_rows:
        if r["first_cert"] < ctx_cut or r["host"] in fresh_hosts or r["host"].startswith("www."):
            continue
        hint = B.subdomain_hint(r["host"], r["domain"])
        if hint.startswith("internal IT system") or hint.startswith("email marketing"):
            continue
        context.append({**r, "_meaning": hint})
    context.sort(key=lambda x: x["first_cert"], reverse=True)
    return fresh, counts, context


def run_new_domains(cfg, today, status):
    try:
        doms, src = B.new_domains()
    except Exception as e:  # noqa: BLE001
        status.append(f"New domains: FAILED: {str(e)[:160]}")
        return []
    seen = {r["domain"] for r in read_csv(DOM_CSV)}
    rows, budget = [], cfg.get("max_rdap", 40)
    company_info = {}
    for c in cfg["companies"]:
        main = (c.get("domains") or [None])[0]
        if main and budget > 0:
            try:
                company_info[c["ticker"]] = B.rdap(main)
            except Exception:  # noqa: BLE001
                company_info[c["ticker"]] = {}
            budget -= 1
        for d, k in B.brand_hits(doms, c.get("keywords") or []):
            if d in seen or d in (c.get("domains") or []):
                continue
            seen.add(d)
            info = {}
            if budget > 0:
                try:
                    info = B.rdap(d)
                except Exception:  # noqa: BLE001
                    info = {}
                budget -= 1
                time.sleep(0.5)
            guess = B.who_owns(info, company_info.get(c["ticker"], {}))
            meaning = ("Company-registered brand domain: a new product, campaign or market is being prepared."
                       if guess.startswith(("likely", "possibly the company")) else
                       "Brand-protection registrar: could be the company or a rival's agent; read the name."
                       if guess.startswith("possibly a company") else
                       "Probably a squatter, reseller or fan site: matters only if it names an unannounced product.")
            rows.append({"run_date": today.isoformat(), "ticker": c["ticker"], "domain": d, "keyword": k,
                         "registrar": info.get("registrar", ""), "registered": info.get("registered", ""),
                         "owner_guess": guess, "_meaning": meaning})
    status.append(f"New domains: worked ({len(doms):,} new domains scanned, {src}; {len(rows)} brand matches)")
    append_csv(DOM_CSV, DOM_COLS, rows)
    return rows


def report(cfg, today, tm, tm_ok, subs, sub_counts, doms, status, context=()):
    own = [r for r in tm if r["group"] == "own"]
    own_new = [r for r in own if r["event"] == "new filing"]
    itu = [r for r in own_new if "intent" in r["basis"]]
    aband = [r for r in own if r["event"] == "abandoned"]
    peer_new = [r for r in tm if r["group"] == "peer" and r["event"] == "new filing"]
    brand = [r for r in tm if r["group"] == "brand"]
    company_doms = [r for r in doms if r["owner_guess"].startswith(("likely", "possibly the company"))]
    L = [f"# Trademark and domain filings: {today.isoformat()}", "",
         "New trademark filings, new HTTPS subdomains and newly registered brand domains: the paper trail "
         "a company leaves before it announces a product, a market or a campaign.", "", "## Headlines", ""]
    by_t = {}
    for r in own_new:
        by_t[r["ticker"]] = by_t.get(r["ticker"], 0) + 1
    split = ", ".join(f"{t} {n}" for t, n in sorted(by_t.items()))
    if tm_ok:
        L += [f"- Your companies' new trademark filings: {len(own_new)}" + (f" ({split})" if split else ""),
              f"- Intent-to-use filings (product not on sale yet): {len(itu)}",
              f"- Abandoned trademarks (name dropped): {len(aband)}",
              f"- Rivals' new trademark filings: {len(peer_new)}",
              f"- Others filing your brand words: {len(brand)}"]
    else:
        L += ["- Trademarks: not checked this week (see Run status)."]
    L += [f"- New subdomains in certificate logs: {len(subs)}",
          f"- New domains containing your brand words: {len(doms)}, of which {len(company_doms)} look company-registered", ""]

    def tm_table(rows, title, empty):
        L.extend([f"## {title}", ""])
        if not rows:
            L.extend([empty, ""])
            return
        L.append("| Ticker | Event | Mark | Owner | Classes | Basis | Filed | Goods (start) | What it may mean | Link |")
        L.append("|---|---|---|---|---|---|---|---|---|---|")
        for r in sorted(rows, key=lambda x: (x["ticker"], x["filed"]), reverse=False):
            cls = B.class_meaning([int(x) for x in r["classes"].split(";") if x])
            L.append(f"| {r['ticker']} | {r['event']} | {cell(r['mark'], 40)} | {cell(r['owner'], 40)} | {cell(cls, 60)} | "
                     f"{r['basis']} | {r['filed']} | {cell(r['goods'], 90)} | {cell(r['_meaning'], 200)} | "
                     f"[TSDR]({B.tsdr_link(r['serial'])}) |")
        L.append("")

    if tm_ok:
        tm_table(own, "Your companies' trademark activity", "No new filings, abandonments or registrations in the window.")
        tm_table(peer_new, "Rivals' new trademark filings", "None this week.")
        tm_table(brand, "Others filing your brand words", "None this week.")
    else:
        L += ["## Your companies' trademark activity", "",
              "Not checked: add the free `USPTO_API_KEY` secret (steps in TRADEMARKS_DOMAINS.md). "
              "The same key also turns on patents in the contracts + patents tracker.", ""]

    L += ["## New subdomains (certificate logs)", ""]
    if subs:
        L += ["| Ticker | Host | First certificate | What it may mean |", "|---|---|---|---|"]
        for r in sorted(subs, key=lambda x: x["first_cert"], reverse=True)[:60]:
            L.append(f"| {r['ticker']} | {r['host']} | {r['first_cert']} | {cell(r['_meaning'], 160)} |")
        if len(subs) > 60:
            L.append(f"\n…and {len(subs) - 60} more in subdomains.csv.")
    else:
        L.append(f"No subdomain got its first certificate in the last {cfg.get('subdomain_days', 30)} days.")
    if context:
        n = cfg.get("context_days", 120)
        L += ["", f"### Built in the last {n} days (context, already reported or from the first run)", "",
              "Internal IT machines and email-marketing hosts are left out. Dates from Cert Spotter are the "
              "current certificate's date, which can be a renewal.", "",
              "| Ticker | Host | First certificate | What it may mean |", "|---|---|---|---|"]
        for r in context[:30]:
            L.append(f"| {r['ticker']} | {r['host']} | {r['first_cert']} | {cell(r['_meaning'], 160)} |")
    if sub_counts:
        L += ["", "Names on file: " + ", ".join(f"{d} {n:,}" for d, n in sub_counts.items()) + "."]
    L += ["", "## New domains with your brand words", ""]
    if doms:
        L += ["| Ticker | Domain | Registrar | Registered | Who probably owns it | What it may mean |", "|---|---|---|---|---|---|"]
        for r in sorted(doms, key=lambda x: (not x["owner_guess"].startswith("likely"), x["ticker"], x["domain"]))[:60]:
            L.append(f"| {r['ticker']} | {r['domain']} | {cell(r['registrar'], 40)} | {r['registered']} | "
                     f"{r['owner_guess']} | {cell(r['_meaning'], 160)} |")
    else:
        L.append("None this week.")
    ok = sum(1 for s in status if ": worked" in s)
    bad = sum(1 for s in status if "FAILED" in s or "could not" in s)
    L += ["", "## Run status", "", f"{ok} steps worked, {bad} failed."] + [f"- {s}" for s in status]
    L += ["", "Sources: USPTO trademark daily application files (Open Data Portal, TRTDXFAP); crt.sh and "
          "Cert Spotter certificate transparency logs; WhoisDS free newly registered domain list; RDAP via rdap.org.", ""]
    (OUT / "LATEST.md").write_text("\n".join(L), encoding="utf-8")


def main():
    cfg = yaml.safe_load((ROOT / "trademarks_domains.yaml").read_text(encoding="utf-8"))
    OUT.mkdir(parents=True, exist_ok=True)
    today = dt.date.today()
    status = []
    tm, tm_ok = run_trademarks(cfg, today, status)
    append_csv(TM_CSV, TM_COLS, tm)
    subs, counts, context = run_subdomains(cfg, today, status)
    doms = run_new_domains(cfg, today, status)
    report(cfg, today, tm, tm_ok, subs, counts, doms, status, context)
    print((OUT / "LATEST.md").read_text(encoding="utf-8")[:3000])
    return 0


if __name__ == "__main__":
    sys.exit(main())
