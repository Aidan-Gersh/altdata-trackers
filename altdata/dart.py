"""
dart.py: Korean company filings from DART (Korea's version of the SEC's EDGAR).

WHY THIS IS USEFUL FOR A PITCH
    Korean companies (Samsung Biologics, Celltrion, SK Hynix, Hyundai...) don't file with the
    SEC, but Korean rules force them to disclose a lot, fast:
      * "Single sales/supply contract" filings: every big contract win, with its dollar size,
        often months before it shows up in revenue. For a CDMO like Samsung Biologics this is
        close to a live order book.
      * "PP&E acquisition" / "new facility investment": new plants, with the amount.
      * Preliminary earnings, major-shareholder and insider stake changes.
      * Quarterly financial statements line by line (PP&E, contract assets, inventory...),
        which is what the forensic checks need.

WHERE THE DATA COMES FROM
    1. search_filings(): the public DART website search (no key needed).
    2. financials(): the official OpenDART API, which needs a free key. Sign up at
       https://opendart.fss.or.kr (site is in Korean; the sign-up is "인증키 신청"), then put the
       key in the environment variable DART_API_KEY (on GitHub: a repo Secret with that name).

    A company's DART "corp_code" is an 8-digit number (Samsung Biologics = 00877059). It is
    different from its 6-digit stock code (207940).

HOW TO RUN
    python -m altdata.dart 삼성바이오로직스 00877059
"""
import os
import re
import sys
import time
import datetime as dt

import pandas as pd
import requests
from bs4 import BeautifulSoup

from .common import get_json, save

BROWSER = {"User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
                         "(KHTML, like Gecko) Chrome/120 Safari/537.36"}

# Korean report names -> plain English. Checked in order; the first match wins.
GLOSSARY = [
    ("단일판매ㆍ공급계약해지", "Contract TERMINATED (single sales/supply contract)"),
    ("단일판매ㆍ공급계약", "Contract win (single sales/supply contract)"),
    ("유형자산취득결정", "PP&E acquisition decision (new plant/equipment)"),
    ("신규시설투자", "New facility investment"),
    ("타법인주식및출자증권취득결정", "Decision to buy shares in another company"),
    ("영업(잠정)실적", "Preliminary earnings"),
    ("매출액또는손익구조", "Revenue/profit changed 15%+ vs last year"),
    ("분기보고서", "Quarterly report"),
    ("반기보고서", "Half-year report"),
    ("사업보고서", "Annual report"),
    ("감사보고서", "Audit report"),
    ("최대주주등소유주식변동신고서", "Major shareholder stake change"),
    ("임원ㆍ주요주주특정증권등소유상황보고서", "Insider / major holder ownership report"),
    ("주식등의대량보유상황보고서", "5%+ holder report"),
    ("기업설명회", "Investor relations (IR) event"),
    ("현금ㆍ현물배당", "Dividend decision"),
    ("자기주식", "Treasury stock (buyback) related"),
    ("조회공시", "Exchange inquiry response"),
    ("풍문또는보도에대한해명", "Response to rumor or press report"),
    ("투자설명서", "Prospectus"),
    ("증권신고서", "Securities registration (share/bond sale)"),
    ("특허권취득", "Patent acquired"),
    ("동일인등출자계열회사와의상품ㆍ용역거래", "Related-party deals with group affiliates"),
    ("대규모내부거래", "Large related-party transaction"),
    ("대규모기업집단현황공시", "Large business group (chaebol) disclosure"),
    ("지속가능경영보고서", "Sustainability report"),
    ("기타경영사항", "Other management matter"),
    ("주요사항보고서", "Major event report"),
]


def translate(name):
    plain = re.sub(r"\s+", "", name or "")
    prefix = "[Amended] " if "정정" in plain[:8] else ""
    for ko, en in GLOSSARY:
        if ko in plain:
            return prefix + en
    return prefix + "(untranslated) " + (name or "")


def search_filings(corp_name, corp_code="", start=None, end=None, max_pages=10):
    """
    Every DART filing by a company between two dates (YYYYMMDD), newest first.
    Returns date, Korean report name, English translation, filer, receipt number and a link.
    """
    end = end or dt.date.today().strftime("%Y%m%d")
    start = start or (dt.date.today() - dt.timedelta(days=365)).strftime("%Y%m%d")
    s = requests.Session()
    s.headers.update(BROWSER)
    s.get("https://dart.fss.or.kr/dsab007/main.do", timeout=30)   # picks up the site's cookie
    rows = []
    for page in range(1, max_pages + 1):
        r = s.post("https://dart.fss.or.kr/dsab007/detailSearch.ax", timeout=30, data={
            "currentPage": page, "maxResults": 100, "maxLinks": 10, "sort": "date", "series": "desc",
            "textCrpCik": corp_code, "textCrpNm": corp_name, "startDate": start, "endDate": end,
            "finalReport": "recent"})
        r.raise_for_status()
        soup = BeautifulSoup(r.text, "html.parser")
        trs = soup.select("tbody#tbody tr")
        got = 0
        for tr in trs:
            tds = tr.find_all("td")
            link = tr.select_one("a[href*='rcpNo=']")
            if len(tds) < 5 or not link:
                continue
            rcp = re.search(r"rcpNo=(\d+)", link["href"]).group(1)
            name = " ".join(link.get_text(" ").split())
            rows.append({
                "date": tds[4].get_text(strip=True).replace(".", "-"),
                "report_ko": name,
                "report_en": translate(name),
                "filer": tds[3].get_text(" ", strip=True),
                "rcp_no": rcp,
                "url": f"https://dart.fss.or.kr/dsaf001/main.do?rcpNo={rcp}",
            })
            got += 1
        if got < 100:
            break
        time.sleep(1)
    return pd.DataFrame(rows, columns=["date", "report_ko", "report_en", "filer", "rcp_no", "url"])


def api_key():
    return os.environ.get("DART_API_KEY", "").strip()


REPORTS = [("11013", "Q1"), ("11012", "Q2"), ("11014", "Q3"), ("11011", "Q4")]


def financials(corp_code, years=3, fs_div="CFS"):
    """
    Full financial statements, every quarter, for the last `years` years (needs DART_API_KEY).
    fs_div: CFS = consolidated, OFS = parent-only.
    Columns: period (e.g. 2026Q3), sj_div (BS balance sheet / IS / CIS / CF / SCE), account_id
    (IFRS tag, e.g. ifrs-full_PropertyPlantAndEquipment), account_nm (Korean name),
    amount (this period; for income items in Q1-Q3 the 3-month number), amount_ytd (year to date).
    Q4 rows come from the annual report, so income items there are FULL-YEAR numbers.
    """
    key = api_key()
    if not key:
        raise RuntimeError("Set DART_API_KEY (free at https://opendart.fss.or.kr)")
    this_year = dt.date.today().year
    frames = []
    for year in range(this_year - years + 1, this_year + 1):
        for code, q in REPORTS:
            data = get_json("https://opendart.fss.or.kr/api/fnlttSinglAcntAll.json", params={
                "crtfc_key": key, "corp_code": corp_code, "bsns_year": str(year),
                "reprt_code": code, "fs_div": fs_div})
            if data.get("status") != "000":       # 013 = that report isn't out yet
                continue
            df = pd.DataFrame(data.get("list", []))
            df["period"] = f"{year}{q}"
            frames.append(df)
            time.sleep(0.3)
    if not frames:
        return pd.DataFrame()
    df = pd.concat(frames, ignore_index=True)

    def num(x):
        try:
            return float(str(x).replace(",", ""))
        except ValueError:
            return None
    df["amount"] = df["thstrm_amount"].map(num)
    df["amount_ytd"] = df.get("thstrm_add_amount", pd.Series(index=df.index)).map(num)
    return df[["period", "sj_div", "account_id", "account_nm", "amount", "amount_ytd", "currency"]
              if "currency" in df.columns else ["period", "sj_div", "account_id", "account_nm", "amount", "amount_ytd"]]


if __name__ == "__main__":
    name = sys.argv[1] if len(sys.argv) > 1 else "삼성바이오로직스"
    code = sys.argv[2] if len(sys.argv) > 2 else "00877059"
    f = search_filings(name, code)
    print(f[["date", "report_en", "url"]].head(20).to_string(index=False))
    save(f, "dart_filings")
    if api_key():
        fin = financials(code)
        print(fin[fin["account_id"].str.contains("PropertyPlantAndEquipment|ContractAssets", na=False)].to_string(index=False))
