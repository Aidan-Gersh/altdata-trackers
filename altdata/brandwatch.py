"""
brandwatch.py: early hints of new products from trademark filings, web certificates and new domains.

Plain English: before a company launches a product it usually (1) files a trademark for the
name, often months ahead and "intent to use", (2) sets up a web address for it, which leaves a
public trace in the certificate logs every HTTPS site must be listed in, and (3) registers
new domain names. All three are public and free to read:

    USPTO trademark daily files   every new US trademark application, published daily.
                                  Needs the free USPTO_API_KEY secret (same one patents use).
    crt.sh / Cert Spotter         certificate transparency logs: every subdomain that ever got
                                  an HTTPS certificate (e.g. omnipod6.insulet.com). No key.
    WhoisDS daily list            domains registered worldwide in the last few days (free
                                  list, via the cenk/nrd mirror, which keeps the last 10 days). No key.
    RDAP (rdap.org)               who a domain is registered through (registrar, name servers).
                                  Company-run registrars (MarkMonitor, CSC...) = likely the company.
"""
import base64
import datetime as dt
import io
import os
import re
import time
import zipfile
import xml.etree.ElementTree as ET

import requests

from .common import _headers

# ---------------------------------------------------------------------------
# What a finding probably means (rule-based labels used in the report tables)
# ---------------------------------------------------------------------------
NICE = {  # trademark class -> plain-English product type
    1: "chemicals", 3: "cosmetics / cleaning", 5: "drugs / medical supplies", 9: "software / apps / devices",
    10: "medical devices", 16: "printed / packaging", 21: "containers / kitchen", 25: "clothing",
    29: "food (processed)", 30: "food (staples, snacks, coffee)", 31: "fresh produce", 32: "drinks (non-alcoholic)",
    33: "alcoholic drinks", 35: "retail / advertising / business services", 36: "finance / insurance",
    38: "telecom", 39: "transport / delivery", 40: "manufacturing for others (e.g. CDMO)",
    41: "education / events", 42: "software as a service / R&D / lab services", 43: "restaurants",
    44: "medical / health services", 45: "legal / licensing",
}

SUBDOMAIN_HINTS = [  # (word in the host, what it may mean); a host can get up to two labels
    (r"gts", "SAP Global Trade Services = customs/export compliance: often set up for new import/export flows (tariffs, new countries, a new plant)"),
    (r"intl|international|global|eu|emea|apac|latam|uk|de|fr|es|it|nl|jp|kr|cn|au|ca|mx|br|in", "international: a country or region site (expansion)"),
    (r"registry", "patient/device registry: real-world evidence for a label expansion or a payer argument"),
    (r"speaker|hcp|clinic|provider|patient|rx|pharm|trial|study|expert", "healthcare / doctor program: a commercial or clinical push to prescribers"),
    (r"shop|store|buy|cart|checkout|order", "online store: a direct-to-consumer push or a new product page"),
    (r"careers?|jobs?|talent|recruit", "hiring site: a new team or location"),
    (r"pay|billing|subscri|rewards|loyalty|member", "payments / subscriptions: a new pricing or loyalty model"),
    (r"myaccount|account|portal|login|connect|app|cloud|my", "customer app / portal: a new digital product or customer platform"),
    (r"r\d|v\d|release|next|new|gen\d", "a new version or release of a platform being built"),
    (r"stag|stage|uat|sit|qa|tst|test|beta|preview|sandbox|pilot|dev|devint", "test/dev environment: something being built that isn't public yet"),
    (r"ir|investor|shareholder", "investor relations: watch for an event or a new IR site"),
    (r"api|developer|sdk|partner", "developer / partner platform: a new integration or data product"),
    (r"em|email|click|view|links?|news|marketing|mkt", "email marketing: a new campaign or program"),
    (r"sap|oracle|workday|databricks|snowflake|okta|sso|vpn|mail|smtp|autodiscover|sharepoint|citrix|fiori|vh\w+", "internal IT system: usually housekeeping, not a product signal"),
]

CORPORATE_REGISTRARS = ["markmonitor", "csc corporate", "corporation service company", "com laude", "safenames",
                        "corsearch", "brandsight", "godaddy corporate", "nom-iq", "lexsynergy", "ascio", "instra",
                        "clarivate", "comlaude", "authentic web", "101domain grs", "abion", "ip twins", "netnames",
                        "global domains international", "key-systems"]


def subdomain_hint(host, domain=None):
    """Up to two plain-English labels for what a new subdomain may be for."""
    label = host[: -len(domain) - 1] if domain and host.endswith("." + domain) else host.rsplit(".", 2)[0]
    tokens = [t for t in re.split(r"[^a-z0-9]+", label.lower()) if t]
    out = []
    for pat, meaning in SUBDOMAIN_HINTS:
        if any(re.fullmatch(f"(?:{pat})", t) or len((re.search(f"(?:{pat})", t) or [""])[0]) >= 4
               for t in tokens) and meaning not in out:
            out.append(meaning)
        if len(out) == 2:
            break
    return "; ".join(out) or "unlabeled: read the name; a new product or campaign name here is the classic launch tell"


def _get(url, params=None, headers=None, timeout=60, tries=3, stream=False, allow_redirects=True):
    last = None
    for attempt in range(tries):
        try:
            r = requests.get(url, params=params, headers=_headers(headers), timeout=timeout,
                             stream=stream, allow_redirects=allow_redirects)
        except requests.RequestException as e:
            last = e
            time.sleep(3 * (attempt + 1))
            continue
        if r.status_code in (429, 500, 502, 503, 504):
            last = RuntimeError(f"HTTP {r.status_code} from {url.split('?')[0]}")
            time.sleep(5 * (attempt + 1))
            continue
        return r
    raise last


# ---------------------------------------------------------------------------
# 1) Certificate transparency: subdomains of the company's domains
# ---------------------------------------------------------------------------
def ct_hosts(domain):
    """
    {host: earliest certificate date (YYYY-MM-DD)} for every name under `domain` that has ever
    had an HTTPS certificate. crt.sh first (full history); Cert Spotter if crt.sh is down
    (Cert Spotter only shows current certificates, so its dates are 'seen since', not 'first ever').
    Returns (hosts, source).
    """
    try:
        r = _get("https://crt.sh/", params={"q": f"%.{domain}", "output": "json"}, timeout=120)
        r.raise_for_status()
        hosts = {}
        for row in r.json():
            day = (row.get("not_before") or "")[:10]
            for name in (row.get("name_value") or "").lower().split("\n"):
                name = name.strip().lstrip("*.")
                if name.endswith(domain) and day:
                    if name not in hosts or day < hosts[name]:
                        hosts[name] = day
        return hosts, "crt.sh"
    except Exception as e:  # noqa: BLE001  crt.sh is often overloaded; fall back
        crt_err = str(e)[:120]
    hosts, after = {}, None
    for _ in range(10):
        params = {"domain": domain, "include_subdomains": "true", "expand": "dns_names"}
        if after:
            params["after"] = after
        r = _get("https://api.certspotter.com/v1/issuances", params=params)
        if r.status_code != 200:
            raise RuntimeError(f"crt.sh failed ({crt_err}); Cert Spotter HTTP {r.status_code}")
        rows = r.json()
        if not rows:
            break
        for row in rows:
            day = (row.get("not_before") or "")[:10]
            for name in row.get("dns_names") or []:
                name = name.lower().lstrip("*.")
                if name.endswith(domain) and day and (name not in hosts or day < hosts[name]):
                    hosts[name] = day
        after = rows[-1].get("id")
        time.sleep(1)
    return hosts, "Cert Spotter (crt.sh was down)"


# ---------------------------------------------------------------------------
# 2) Newly registered domains containing a brand word
# ---------------------------------------------------------------------------
def new_domains(days=7):
    """
    Set of domains registered in about the last `days` days. Tries the cenk/nrd mirror's
    10-day list first (one download covers a whole week), then WhoisDS day files.
    Returns (domains, source).
    """
    try:
        r = _get("https://dl.cenk.app/nrd/nrd-last-10-days.txt", timeout=180)
        r.raise_for_status()
        doms = {d.strip().lower() for d in r.text.splitlines() if d.strip() and not d.startswith("#")}
        if len(doms) > 1000:
            return doms, "WhoisDS free list, last 10 days (cenk/nrd mirror)"
    except Exception:  # noqa: BLE001
        pass
    doms, got = set(), 0
    for back in range(1, days + 1):
        day = (dt.date.today() - dt.timedelta(days=back)).isoformat()
        token = base64.b64encode(f"{day}.zip".encode()).decode()
        try:
            r = _get(f"https://www.whoisds.com//whois-database/newly-registered-domains/{token}/nrd", timeout=120)
            if r.status_code != 200 or r.content[:2] != b"PK":
                continue
            with zipfile.ZipFile(io.BytesIO(r.content)) as z:
                for n in z.namelist():
                    doms |= {d.strip().lower() for d in z.read(n).decode("utf-8", "ignore").splitlines() if d.strip()}
            got += 1
        except Exception:  # noqa: BLE001
            continue
    if not got:
        raise RuntimeError("no new-domain list could be downloaded (cenk mirror and WhoisDS both failed)")
    return doms, f"WhoisDS free daily files ({got} days)"


def brand_hits(domains, keywords):
    """Domains whose name (before the last dot) contains any keyword (letters/digits only compare)."""
    keys = [re.sub(r"[^a-z0-9]", "", k.lower()) for k in keywords if k]
    out = []
    for d in domains:
        flat = re.sub(r"[^a-z0-9]", "", d.rsplit(".", 1)[0])
        for k in keys:
            if k and k in flat:
                out.append((d, k))
                break
    return sorted(out)


def rdap(domain):
    """Registrar name, name servers and registration date for a domain (rdap.org, no key)."""
    r = _get(f"https://rdap.org/domain/{domain}", headers={"Accept": "application/rdap+json"}, timeout=30, tries=2)
    if r.status_code != 200:
        return {}
    j = r.json()
    registrar = ""
    for ent in j.get("entities") or []:
        if "registrar" in (ent.get("roles") or []):
            for item in (ent.get("vcardArray") or [None, []])[1]:
                if item and item[0] == "fn":
                    registrar = item[3]
    ns = sorted({(n.get("ldhName") or "").lower().rstrip(".") for n in j.get("nameservers") or []} - {""})
    reg = next((e.get("eventDate", "")[:10] for e in j.get("events") or [] if e.get("eventAction") == "registration"), "")
    return {"registrar": registrar, "nameservers": ns, "registered": reg}


def who_owns(info, company_info):
    """Guess whether the company itself registered a domain."""
    reg = (info.get("registrar") or "").lower()
    same_ns = set(info.get("nameservers") or []) & set(company_info.get("nameservers") or [])
    if same_ns:
        return "likely the company (same name servers as its main site)"
    if company_info.get("registrar") and reg and reg == (company_info.get("registrar") or "").lower():
        return "possibly the company (same registrar as its main site)"
    if any(c in reg for c in CORPORATE_REGISTRARS):
        return "possibly a company (brand-protection registrar)"
    if not info:
        return "unknown (no registry answer)"
    return "probably a third party (retail registrar)"


# ---------------------------------------------------------------------------
# 3) USPTO trademark daily application files (Open Data Portal, free key)
# ---------------------------------------------------------------------------
ODP_PRODUCT = "https://api.uspto.gov/api/v1/datasets/products/TRTDXFAP"


def uspto_key():
    return os.environ.get("USPTO_API_KEY", "").strip()


def _file_links(obj, out):
    if isinstance(obj, dict):
        uri = obj.get("fileDownloadURI") or obj.get("fileDownloadUrl")
        if uri:
            out.append((obj.get("fileName") or uri.rsplit("/", 1)[-1], uri))
        for v in obj.values():
            _file_links(v, out)
    elif isinstance(obj, list):
        for v in obj:
            _file_links(v, out)
    return out


def trademark_daily_files(days=8, debug=False):
    """[(file name, download url)] for the daily trademark application files of the last `days` days."""
    end = dt.date.today()
    params = {"fileDataFromDate": (end - dt.timedelta(days=days)).isoformat(),
              "fileDataToDate": end.isoformat(), "includeFiles": "true"}
    r = _get(ODP_PRODUCT, params=params, headers={"X-API-KEY": uspto_key()})
    if debug:
        print("USPTO product", r.status_code, r.text[:500])
    r.raise_for_status()
    links = _file_links(r.json(), [])
    links = [(n, u) for n, u in links if n.lower().endswith(".zip")]
    return sorted(set(links))


def download_daily_file(url):
    """Bytes of one daily zip. The USPTO link redirects to a storage server; the key goes only to USPTO."""
    r = _get(url, headers={"X-API-KEY": uspto_key()}, timeout=300, allow_redirects=False)
    if r.status_code in (301, 302, 303, 307, 308):
        r = _get(r.headers["Location"], timeout=300)
    r.raise_for_status()
    return r.content


def _t(el, tag):
    x = el.find(tag)
    return (x.text or "").strip() if x is not None and x.text else ""


def _basis(header):
    flags = {child.tag: (child.text or "").strip().upper() for child in header}
    def on(*names):
        return any(flags.get(n) == "T" for n in names)
    if on("intent-to-use-current-in"):
        return "intent to use (not selling yet)"
    if on("use-application-currently-in", "filing-basis-current-1a-in"):
        return "already in use"
    if on("sect-66a-current-in"):
        return "international (Madrid) extension"
    if on("sect-44e-current-in", "sect-44d-current-in"):
        return "foreign registration basis"
    if on("intent-to-use-in"):
        return "intent to use (not selling yet)"
    if on("use-application-in"):
        return "already in use"
    return "unknown basis"


def _date(s):
    return f"{s[:4]}-{s[4:6]}-{s[6:8]}" if len(s) == 8 and s.isdigit() else s


def parse_daily_xml(fileobj):
    """
    Yield one dict per case file in a USPTO trademark daily XML (streamed, so 1 GB files are fine).
    Keys: serial, mark, owners, filed, status_code, status_date, registered, classes, goods, basis.
    """
    for _, el in ET.iterparse(fileobj, events=("end",)):
        if el.tag != "case-file":
            continue
        h = el.find("case-file-header")
        if h is None:
            el.clear()
            continue
        owners = [_t(o, "party-name") for o in el.iter("case-file-owner") if _t(o, "party-name")]
        classes = sorted({int(c.text) for c in el.iter("international-code")
                          if c.text and c.text.strip().isdigit() and 0 < int(c.text) < 46})
        goods = [_t(s, "text") for s in el.iter("case-file-statement") if _t(s, "type-code").startswith("GS")]
        yield {
            "serial": _t(el, "serial-number"),
            "mark": _t(h, "mark-identification") or "(design / logo only)",
            "owners": sorted(set(owners)),
            "filed": _date(_t(h, "filing-date")),
            "status_code": _t(h, "status-code"),
            "status_date": _date(_t(h, "status-date")),
            "registered": _date(_t(h, "registration-date")),
            "classes": classes,
            "goods": " | ".join(goods)[:400],
            "basis": _basis(h),
        }
        el.clear()


def iter_zip_cases(blob):
    with zipfile.ZipFile(io.BytesIO(blob)) as z:
        for n in z.namelist():
            if n.lower().endswith(".xml"):
                with z.open(n) as f:
                    yield from parse_daily_xml(f)


def norm(s):
    return re.sub(r"[^A-Z0-9 ]", "", (s or "").upper().replace("&", " AND ")).strip()


def tsdr_link(serial):
    return f"https://tsdr.uspto.gov/#caseNumber={serial}&caseType=SERIAL_NO&searchType=statusSearch"


def class_meaning(classes):
    return ", ".join(f"{c} {NICE.get(c, '')}".strip() for c in classes[:4]) or "n/a"


def status_event(case, since):
    """'new filing' / 'abandoned' / 'registered' / '' for what happened to a case recently."""
    code = case.get("status_code") or ""
    if case.get("filed") and case["filed"] >= since:
        return "new filing"
    if code.startswith("6") and (case.get("status_date") or "") >= since:
        return "abandoned"
    if case.get("registered") and case["registered"] >= since:
        return "registered"
    return ""
