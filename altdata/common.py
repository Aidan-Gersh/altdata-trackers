"""
common.py: small helpers every other file uses.

You normally don't need to touch this file. The two things to know:
    get_json(url)  -> downloads a web address and turns the JSON reply into Python dicts/lists
    save(df, name) -> writes a table to outputs/name_YYYY-MM-DD.csv so you can open it in Excel
"""
import os
import time
import datetime as dt

import requests
import pandas as pd

from . import config


def user_agent():
    """The 'name tag' we send with every request so websites know who is asking."""
    contact = config.CONTACT or os.environ.get("ALTDATA_CONTACT", "")
    if not contact:
        contact = "altdata-toolkit student-research (set CONTACT in altdata/config.py)"
    return f"altdata-toolkit/1.0 {contact}"


def _headers(extra=None):
    h = {"User-Agent": user_agent(), "Accept": "application/json, text/html;q=0.9, */*;q=0.8"}
    if extra:
        h.update(extra)
    return h


def get(url, params=None, headers=None, tries=3, pause=1.5, timeout=30):
    """
    Download a URL and return the 'response' object.
    If the site says 'slow down' (429) or has a hiccup (5xx), wait and try again.
    """
    last = None
    for attempt in range(tries):
        r = requests.get(url, params=params, headers=_headers(headers), timeout=timeout)
        if r.status_code in (429, 500, 502, 503, 504):
            last = r
            time.sleep(pause * (attempt + 1) * 2)   # wait a bit longer each time
            continue
        r.raise_for_status()   # turns 403/404 etc. into a clear Python error
        return r
    last.raise_for_status()
    return last


def get_json(url, params=None, headers=None, **kw):
    """Download a URL and parse the JSON reply."""
    return get(url, params=params, headers=headers, **kw).json()


def post_json(url, payload, tries=3):
    """Send JSON to a URL (some APIs, like USAspending, want this) and parse the reply."""
    for attempt in range(tries):
        r = requests.post(url, json=payload, headers=_headers({"Content-Type": "application/json"}), timeout=60)
        if r.status_code in (429, 500, 502, 503, 504) and attempt < tries - 1:
            time.sleep(3 * (attempt + 1))
            continue
        r.raise_for_status()
        return r.json()


def save(df, name, folder=None):
    """
    Save a table to a CSV with today's date in the file name, e.g. outputs/abnb_jobs_2026-12-14.csv.
    Dating the file matters: alt data is most useful as a time series, so if you re-run the
    same scraper every week you build up a history the market doesn't have.
    """
    folder = folder or config.OUTPUT_FOLDER
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, f"{name}_{dt.date.today().isoformat()}.csv")
    df.to_csv(path, index=False)
    print(f"Saved {len(df)} rows -> {path}")
    return path


def today():
    return dt.date.today()
